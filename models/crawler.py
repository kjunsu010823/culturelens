# models/crawler.py

from sqlalchemy import Column, Integer, String, Text, DateTime, func
from sqlalchemy.ext.declarative import declarative_base # 비동기 DB 설정과 호환성을 위해 사용
from datetime import datetime

# database.py에서 정의된 Base 객체를 사용합니다.
# (프로젝트 구조상 models/__init__.py 또는 database.py에서 Base를 가져와야 합니다.)
# 여기서는 편의를 위해 임시로 Base를 정의합니다.
# from backend_server.database import Base 
from database import Base 

class CrawlerData(Base):
    """
    크롤링된 데이터와 AI 평가 점수를 저장하는 테이블
    """
    __tablename__ = "crawler_data"

    # 기본 정보
    id = Column(Integer, primary_key=True, index=True)
    
    # 크롤링 결과
    image_url = Column(Text, nullable=False)
    text_caption = Column(Text)
    
    # AI 평가 점수
    score_a = Column(Integer, nullable=False)
    score_c = Column(Integer, nullable=False)
    
    # 메타 정보 (필터링 및 분류)
    country = Column(String(50), index=True)
    category = Column(String(100), index=True)
    
    # 타임스탬프
    crawled_at = Column(DateTime, default=datetime.utcnow, nullable=True)