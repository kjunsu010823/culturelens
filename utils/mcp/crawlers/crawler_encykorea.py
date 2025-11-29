import time
import urllib.parse
import re
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options # Options만 가져옵니다
# from selenium.webdriver.chrome.service import Service # Service와
# from webdriver_manager.chrome import ChromeDriverManager # ChromeDriverManager는 제거합니다
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def download_image(url):
    """주어진 URL에서 이미지를 다운로드하여 바이트 형태로 반환합니다."""
    try:
        headers = {
            # 브라우저 환경을 모방하기 위한 User-Agent 설정
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status() # HTTP 오류가 발생하면 예외 발생
        return response.content
    except Exception as e:
        print(f"이미지 다운로드 실패: {e}")
        return None


def crawler_encykorea(keyword: str):
    """한국민족문화대백과사전에서 키워드를 검색하고 정보를 크롤링합니다."""
    encoded = urllib.parse.quote(keyword)
    url = f"https://encykorea.aks.ac.kr/Article/Search/{encoded}"

    # 1. 크롬 옵션 설정 (Docker 환경 필수 옵션 추가)
    options = Options()
    
    # Docker 컨테이너 실행에 필수적인 옵션들
    options.add_argument("--headless=new")            # 최신 Headless 모드 사용 (GUI 없이 백그라운드)
    options.add_argument("--no-sandbox")              # Docker 루트 환경에서 실행 시 필수
    options.add_argument("--disable-dev-shm-usage")    # 공유 메모리(/dev/shm) 부족 문제 해결 필수
    options.add_argument("--disable-gpu")             # GPU 렌더링 충돌 방지
    options.add_argument("--window-size=1920,1080")   # 안정적인 화면 크기 설정

    # 2. WebDriver 초기화 (Service 및 ChromeDriverManager 제거)
    try:
        # 컨테이너에 설치된 'chromium' 브라우저를 options와 함께 사용
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        print(f"❌ WebDriver 초기화 실패: {e}")
        return {
            "error": f"WebDriver 초기화 실패: {e}",
            "image_url": None,
            "alt": None,
            "description": None,
        }

    driver.get(url)
    time.sleep(2) # 페이지 로딩 대기

    titles = driver.find_elements(By.CSS_SELECTOR, "div.title")
    detail_url = None
    
    # 검색 결과 목록에서 정확히 일치하는 제목 찾기
    for idx, div in enumerate(titles, 1):
        raw_title = div.text.strip()
        # 괄호 안의 내용 제거 및 공백 제거 후 비교
        clean_title = re.sub(r"\(.*?\)", "", raw_title).strip()
        if clean_title.replace(" ", "") == keyword.replace(" ", ""):
            parent_a = div.find_element(By.XPATH, "./ancestor::a")
            detail_url = parent_a.get_attribute("href")
            break

    if not detail_url:
        driver.quit()
        return {
            "error": "EncyKorea에서 결과 없음",
            "image_url": None,
            "alt": None,
            "description": None,
        }

    # 상세 페이지로 이동
    driver.get(detail_url)
    time.sleep(2)

    try:
        # 이미지가 로딩될 때까지 대기
        img_elem = WebDriverWait(driver, 5).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, 'img[src*="devin.aks.ac.kr/image"]')
            )
        )
        image_url = img_elem.get_attribute("src")
        img_alt = img_elem.get_attribute("alt")
        
        # 설명 텍스트 로딩 대기
        desc_elem = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "p"))
        )
        description = desc_elem.text.strip()
        
    except Exception as e:
        driver.quit()
        return {
            "error": f"상세 페이지 크롤링 중 오류 발생: {e}",
            "image_url": None,
            "alt": None,
            "description": None,
        }
        
    driver.quit()
    return [
        {
            "id": 1,
            "description": description,
            "alt": img_alt,
            "image_url": image_url,
        }
    ]