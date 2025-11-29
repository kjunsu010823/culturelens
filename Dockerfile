# 사용할 Python 기본 이미지 (Python 3.11 버전을 가정)
FROM python:3.11-slim

# 작업 디렉토리 설정 (컨테이너 내부)
WORKDIR /app

# 🔴 필수 수정: 웹 크롤링(Selenium)을 위한 시스템 의존성 설치
# Status code 127 에러를 해결하고 Chromedriver가 작동하도록 합니다.
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    unzip \
    libnss3 \
    default-libmysqlclient-dev \
    && rm -rf /var/lib/apt/lists/*

# 파이썬 의존성 파일 복사 및 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 프로젝트 코드 모두 복사
COPY . .

# Uvicorn 서버를 실행할 포트 노출 (FastAPI 기본 포트 8000)
EXPOSE 8000

# 서버 실행 명령어 정의
# 컨테이너 환경에서는 --reload를 빼고 실행합니다.
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]