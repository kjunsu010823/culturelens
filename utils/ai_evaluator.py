# utils/ai_evaluator.py (새 파일 또는 수정본)

from typing import List, Dict, Any
import httpx
from config import settings
from io import BytesIO

# 외부 AI 서버 URL
AI_EVALUATION_URL = settings.ai_evaluation_url

AI_TIMEOUT_SECONDS = 360.0 # AI 평가 시간을 고려하여 120초(2분)로 연장

# 💡 [수정] S3 키와 캡션을 받아 Presigned URL을 사용하여 AI 요청을 보내는 함수
async def request_ai_evaluation(images_data: List[Dict[str, Any]], captions: List[str]) -> List[Dict[str, Any]]:
    """
    이미지 바이트 데이터와 캡션을 외부 AI 서버에 POST 요청으로 보내고 평가 결과를 받습니다.
    """
    
    # 💡 [핵심 수정] count 필드를 먼저 추가합니다.
    item_count = len(images_data)
    multipart_fields = []
    
    # 1. count 필드 추가
    multipart_fields.append(('count', (None, str(item_count))))
    
    # 2. images 및 captions 필드 추가
    for i, (image_data, caption) in enumerate(zip(images_data, captions)):
        
        # 'images' 필드 (바이트 데이터)
        image_data["content"].seek(0)
        multipart_fields.append(
            ('images', (image_data['filename'], image_data['content'], image_data['content_type']))
        )
        
        # 'captions' 필드 (캡션 텍스트)
        multipart_fields.append(
            ('captions', (None, caption))
        )
        
    # 3. HTTP 요청 전송 (기존 로직 유지)
    try:
        async with httpx.AsyncClient(timeout=AI_TIMEOUT_SECONDS) as client: 
            response = await client.post(
                AI_EVALUATION_URL, 
                files=multipart_fields 
            )
            response.raise_for_status() 
            
            return response.json()
            
    except httpx.HTTPStatusError as e:
        print(f"❌ AI 서버 HTTP 오류: {e.response.status_code} - 응답 본문: {e.response.text}")
        raise ValueError(f"AI 서버 응답 오류: {e.response.status_code} - 응답 본문: {e.response.text}") 
    except httpx.RequestError as e:
        print(f"❌ AI 서버 요청 실패: {e}")
        raise ValueError(f"AI 서버 연결 오류: {e}")
    except Exception as e:
        print(f"❌ AI 평가 중 예상치 못한 오류: {e}")
        raise