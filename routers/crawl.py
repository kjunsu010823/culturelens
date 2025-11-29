# routers/crawl.py (최종 수정본 - POST 유지, GET 수정)

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
from typing import List 
from sqlalchemy.ext.asyncio import AsyncSession # 💡 [수정] AsyncSession 사용을 위해 임포트
from sqlalchemy.orm import Session # 기존 Session 타입은 유지 (AsyncSession으로 대체 권장)

# 프로젝트 루트 기준 경로로 import (경로가 올바르다고 가정)
from utils.mcp.mcp import run_crawlers 
from starlette.responses import StreamingResponse 
from utils.zipper import create_download_zip
from database import get_db # database.py에서 DB 세션을 가져오는 함수 (필수)
# 💡 [추가/유지] crud에서 필요한 함수 임포트
from crud import get_data_list, get_score_stats, create_crawler_data, get_all_crawler_data_for_download, create_data_from_evaluation 
from schemas.crawler import CrawlerDataSchema, ScoreResponseSchema, CrawlerCreateSchema, DataSearchRequest, DataSearchResponse, EvaluationResultSchema
# 💡 [유틸리티 임포트]
import httpx
from utils.s3 import get_s3_public_url # S3 Presigned URL 생성 함수
from utils.mcp.database import get_all_crawler_results_from_sqlite, clear_all_results # SQLite 읽기 함수
from utils.ai_evaluator import request_ai_evaluation # 외부 AI 요청 함수
from io import BytesIO


router = APIRouter(
    prefix="/api/crawl",
    tags=["Crawl"]
)

# ----------------------------------------------------
# 1. POST /api/crawl (원본 유지 - 내장 DB 저장 로직에 의존)
# ----------------------------------------------------

class CrawlRequest(BaseModel):
    query: str

@router.post("/")
# 💡 [필수 유지] async도, Depends(get_db)도 사용하지 않습니다. 원본 그대로 동기 def 유지.
def start_crawling(request: CrawlRequest): 
    """
    [POST] /api/crawl
    검색어를 받아 크롤링을 수행합니다. (내장 DB 저장 로직에 의존하며, 코드는 수정하지 않음)
    """
    print(f"🔍 크롤링 요청 받음: {request.query}")
    
    if not request.query:
        raise HTTPException(status_code=400, detail="검색어를 입력해주세요.")

    try:
        results = run_crawlers(request.query)
        
        # 참고: 이 시점에서 크롤링 결과를 DB에 저장하는 로직(crud.create_crawler_data)이 추가되어야 합니다.
        
        return {
            "status": "success",
            "message": f"'{request.query}' 크롤링 완료",
            "count": len(results),
            "data": results
        }
    except Exception as e:
        print(f"❌ 에러 발생: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----------------------------------------------------
# 2. GET /api/crawl/data (개별 데이터 상세 조회 API)
# ----------------------------------------------------
@router.get(
    "/data", 
    response_model=List[CrawlerDataSchema], 
    summary="개별 크롤링 데이터 조회 (S3 Presigned URL 반환)"
)
# 💡 [수정] async 추가 및 await 호출 (비동기 오류 해결)
async def get_data(
    category: str = Query(None, description="카테고리 필터"),
    score_min: int = Query(None, description="최소 점수 필터 (scoreA 기준)"),
    limit: int = Query(10, ge=1, description="페이지당 개수"),
    offset: int = Query(0, ge=0, description="페이지 오프셋"),
    # 💡 [수정] AsyncSession 사용을 명시 (db: Session도 작동하지만 AsyncSession 권장)
    db: AsyncSession = Depends(get_db) 
):
    """
    MySQL DB에 저장된 개별 크롤링 데이터를 조회하고 이미지 URL을 S3 Presigned URL로 변환합니다.
    """
    # 💡 [필수] get_data_list 호출 시 await 추가
    data_list = await get_data_list(
        db, 
        category=category, 
        score_min=score_min, 
        limit=limit, 
        offset=offset
    )
    return data_list

# ----------------------------------------------------
# 3. GET /api/crawl/score (카테고리별 평가 점수 조회 API)
# ----------------------------------------------------
@router.get(
    "/score", 
    response_model=List[ScoreResponseSchema], 
    summary="카테고리별 AI 평가 점수 통계 조회 (평균)"
)
# 💡 [수정] async 추가 및 await 호출 (비동기 오류 해결)
async def get_score_stats_api(
    country: str = Query(None, description="국가 필터"),
    db: AsyncSession = Depends(get_db) # 💡 [수정] AsyncSession 사용
):
    """
    MySQL DB에서 카테고리별 scoreA와 scoreC의 평균 점수를 조회합니다.
    """
    # 💡 [필수] get_score_stats 호출 시 await 추가
    stats = await get_score_stats(db, country=country)
    return stats


# ----------------------------------------------------
# 5. POST /download-zip (ZIP 파일 다운로드 API)
# ----------------------------------------------------
@router.post(
    "/download-zip", # 최종 경로: /api/crawl/download-zip
    summary="[POST] 이미지 및 메타데이터 ZIP 파일 다운로드",
    response_class=StreamingResponse
)
async def download_data_zip(
    request: DataSearchRequest,
    file_format: str = Query("csv", description="메타데이터 파일 형식 (csv 또는 json)"),
    db: AsyncSession = Depends(get_db)
):
    """
    검색 조건에 맞는 모든 이미지와 메타데이터를 ZIP 파일로 압축하여 반환합니다.
    """
    if file_format not in ['csv', 'json']:
        raise HTTPException(status_code=400, detail="유효하지 않은 파일 형식입니다. 'csv' 또는 'json'을 사용하세요.")

    # 1. 데이터 조회 (전체 데이터)
    data_list = await get_all_crawler_data_for_download(db, request)
    
    if not data_list:
        raise HTTPException(status_code=404, detail="다운로드할 데이터가 없습니다.")

    # 2. ZIP 파일 생성
    zip_buffer = create_download_zip(data_list, file_format)
    
    # 3. 클라이언트에 스트리밍 응답 전송
    file_name = f"crawler_data_{request.category}_{request.nation}.zip"
    
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition": f"attachment; filename={file_name}"
        }
    )

# ----------------------------------------------------
# 4. POST /api/crawl/evaluate (SQLite 검증 및 MySQL 저장 API)
# ----------------------------------------------------
@router.post(
    "/evaluate", 
    response_model=List[EvaluationResultSchema], 
    summary="[POST] SQLite 크롤링 데이터를 외부 AI로 검증 후 MySQL에 저장"
)
async def evaluate_and_save_data(
    db: AsyncSession = Depends(get_db)
):
    
    # 1. SQLite 데이터 로드
    sqlite_data = get_all_crawler_results_from_sqlite()
    if not sqlite_data:
        raise HTTPException(status_code=404, detail="SQLite에 검증할 크롤링 데이터가 없습니다.")

    # 💡 [핵심 수정] AI 평가를 위해 데이터를 처음 3개로 제한합니다.
    data_to_evaluate = sqlite_data[:3]
    
    if not data_to_evaluate:
         raise HTTPException(status_code=404, detail="AI 평가를 위한 유효 데이터가 없습니다.")

    images_to_send = [] # AI에게 전송할 이미지 바이트 데이터 리스트
    captions_to_send = []
    
    # DB 저장을 위한 S3 키와 메타데이터 리스트
    s3_meta_list = []

    # 2. S3 키를 Presigned URL로 변환하고 이미지 바이트 데이터 다운로드
    # 💡 [수정] 다운로드 개수 출력 (len(data_to_evaluate) = 3)
    print(f"🔗 S3로부터 이미지 {len(data_to_evaluate)}개 다운로드 및 바이트 준비 중...")
    
    async with httpx.AsyncClient(timeout=15.0) as client: # 이미지 다운로드를 위한 클라이언트
        # 💡 [수정] 3개 데이터만 포함된 리스트로 반복
        for item in data_to_evaluate:
            s3_key = item.get("s3_key")
            caption = item.get("caption")
            query = item.get("query")
            
            if not s3_key or not caption:
                continue
                
            # 2-1. Presigned URL 생성
            presigned_url = get_s3_public_url(s3_key)

            # 2-2. 이미지 다운로드 (비동기)
            try:
                response = await client.get(presigned_url)
                response.raise_for_status()
                image_bytes = response.content
                
                # 2-3. AI 전송용 데이터 리스트 준비
                images_to_send.append({
                    "filename": s3_key.split('/')[-1],
                    "content": BytesIO(image_bytes), # BytesIO로 메모리에 담아 전송 준비
                    "content_type": response.headers.get('Content-Type', 'image/jpeg')
                })
                captions_to_send.append(caption)
                
                # 2-4. DB 저장을 위한 메타데이터 저장
                s3_meta_list.append({
                    "s3_key": s3_key,
                    "caption": caption,
                    "query": query
                })

            except Exception as e:
                print(f"❌ 이미지 다운로드/준비 실패 ({s3_key}): {e}")
                continue


    if not images_to_send:
        raise HTTPException(status_code=500, detail="이미지 다운로드 후 AI 서버로 보낼 유효한 데이터가 없습니다.")

    # 3. 외부 AI 평가 서버에 HTTP 요청 (바이트 스트림 전송)
    print(f"🤖 AI 평가 서버에 {len(images_to_send)}개 바이트 데이터 전송 시작...")
    try:
        evaluation_results = await request_ai_evaluation(
            images_data=images_to_send,
            captions=captions_to_send
        )

    except ValueError as e:
        raise HTTPException(status_code=503, detail=f"AI 서버 통신 오류: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI 평가 중 예상치 못한 오류: {str(e)}")

    # 4. AI 평가 결과와 S3 키를 결합하여 MySQL DB에 저장
    final_results = []
    
    for i, (eval_data, s3_meta) in enumerate(zip(evaluation_results, s3_meta_list)):
        db_item = CrawlerCreateSchema(
            image_url=s3_meta["s3_key"], 
            text_caption=s3_meta["caption"],
            score_a=int(eval_data.get('scoreA', 0)), 
            score_c=int(eval_data.get('scoreC', 0)),
            country=s3_meta["query"], 
            category=s3_meta["query"] 
        )
        
        await create_data_from_evaluation(db, db_item)
        
        final_results.append(EvaluationResultSchema(
            id=i + 1,
            caption=s3_meta["caption"],
            scoreA=eval_data.get('scoreA', 0.0),
            scoreC=eval_data.get('scoreC', 0.0)
        ))

    print(f"✅ 총 {len(final_results)}개 데이터 MySQL에 저장 완료.")
    
    # 5. 💡 [핵심 추가] MySQL 저장이 성공한 후, SQLite 임시 데이터 삭제
    try:
        clear_all_results() 
    except Exception as e:
        print(f"⚠️ SQLite 데이터 삭제 실패: {e}")

    return final_results