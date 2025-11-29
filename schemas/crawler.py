# schemas/crawler.py (수정 완료)

from pydantic import BaseModel, Field, HttpUrl
from typing import Optional, List
from datetime import datetime

# ----------------------------------------------------
# 0. 크롤링 데이터 생성 스키마 (crud.py에서 DB 저장 시 사용)
# ----------------------------------------------------
class CrawlerCreateSchema(BaseModel):
    """
    크롤링 데이터를 DB에 저장할 때 사용하는 요청 스키마 (id와 타임스탬프 제외)
    """
    image_url: str # URL 유효성 검사
    text_caption: Optional[str] = None
    score_a: int = Field(..., ge=0, le=100)
    score_c: int = Field(..., ge=0, le=100)
    country: Optional[str] = None
    category: Optional[str] = None

# ----------------------------------------------------
# 1. 개별 데이터 상세 응답 스키마 (GET /crawler/data)
# ----------------------------------------------------
class CrawlerDataSchema(BaseModel):
    """
    개별 크롤링 데이터 레코드의 응답 형태 (DB 테이블 구조와 일치)
    """
    id: int
    image_url: HttpUrl # URL 유효성 검사
    text_caption: Optional[str] = None
    score_a: int = Field(..., ge=0, le=100) # 0~100 사이의 점수 제한
    score_c: int = Field(..., ge=0, le=100)
    country: Optional[str] = None
    category: Optional[str] = None
    crawled_at: Optional[datetime]

    class Config:
        from_attributes = True 

# ----------------------------------------------------
# 2. 통계 점수 응답 스키마 (GET /crawler/score)
# ----------------------------------------------------
class ScoreResponseSchema(BaseModel):
    """
    카테고리별 평균 점수 통계 응답 형태
    """
    category: Optional[str] = None
    # 💡 [수정] crud.py의 get_score_stats 함수가 반환하는 키 이름과 일치하도록 변경
    avg_score_a: float = Field(..., ge=0.0, le=100.0, description="Score A의 평균 점수")
    avg_score_c: float = Field(..., ge=0.0, le=100.0, description="Score C의 평균 점수")

    class Config:
        from_attributes = True

# ----------------------------------------------------
# 3. 데이터 검색 요청 스키마 (POST /data/search Request)
# ----------------------------------------------------
class DataSearchRequest(BaseModel):
    """카테고리와 국가 필터를 정의합니다."""
    category: str = Field(..., description="검색할 카테고리")
    nation: str = Field(..., description="검색할 국가")

# ----------------------------------------------------
# 4. 데이터 검색 응답 스키마 (POST /data/search Response)
# ----------------------------------------------------
class DataSearchResponse(BaseModel):
    """검색된 데이터셋의 통계 정보를 반환합니다."""
    category: str
    image: Optional[HttpUrl] = Field(None, description="검색 조건에 맞는 대표 이미지 URL (S3 Presigned)")
    total_data_set: int = Field(..., description="검색된 총 데이터 개수")
    nation: str
    
    class Config:
        from_attributes = True

# ----------------------------------------------------
# 5. AI 평가 결과 스키마 (POST /api/crawl/evaluate 응답)
# ----------------------------------------------------
class EvaluationResultSchema(BaseModel):
    """
    외부 AI 서버 응답 및 API 응답에 사용되는 단일 평가 결과 스키마
    """
    id: int = Field(..., description="요청 순서 ID")
    caption: str = Field(..., description="평가에 사용된 캡션")
    scoreA: float = Field(..., ge=0.0, le=100.0)
    scoreC: float = Field(..., ge=0.0, le=100.0)

    class Config:
        from_attributes = True