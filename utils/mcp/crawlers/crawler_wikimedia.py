import time
import urllib.parse
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options # Options만 가져옵니다
# from selenium.webdriver.chrome.service import Service # Service 및
# from webdriver_manager.chrome import ChromeDriverManager # ChromeDriverManager 제거
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def download_image(url):
    """주어진 URL에서 이미지를 다운로드하여 바이트 형태로 반환합니다."""
    try:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            )
        }
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        return response.content
    except Exception as e:
        print(f"이미지 다운로드 실패: {e}")
        return None


def crawler_wikimedia(keyword: str, limit: int = 1):
    """Wikimedia Commons에서 키워드를 검색하고 이미지 정보를 크롤링합니다."""
    encoded = urllib.parse.quote(keyword)  # 검색어 변환
    url = f"https://commons.wikimedia.org/w/index.php?search={encoded}&title=Special%3AMediaSearch&type=image"  # wikimedia에서 검색

    # 1. 크롬 옵션 설정 (Docker 환경 필수 옵션 추가)
    options = Options()
    
    # Docker 컨테이너 실행에 필수적인 옵션들 추가
    options.add_argument("--headless=new")            # 최신 Headless 모드 사용
    options.add_argument("--no-sandbox")              # Docker 루트 환경에서 실행 시 필수
    options.add_argument("--disable-dev-shm-usage")    # 공유 메모리(/dev/shm) 부족 문제 해결 필수
    options.add_argument("--disable-gpu")             # GPU 렌더링 충돌 방지
    options.add_argument("--window-size=1920,1080")   # 안정적인 화면 크기 설정

    # 2. WebDriver 초기화 (Service 및 ChromeDriverManager 제거)
    try:
        # Service(ChromeDriverManager().install()) 부분을 제거합니다.
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        print(f"❌ WebDriver 초기화 실패: {e}")
        return [
            {
                "image_url": None,
                "alt": None,
                "description": None,
                "error": f"WebDriver 초기화 실패: {e}",
            }
        ]
        
    driver.get(url)
    time.sleep(2)

    # 자동 스크롤: limit에 맞춰 충분히 스크롤 다운
    scroll_pause_time = 3
    results = []

    last_height = driver.execute_script("return document.body.scrollHeight")
    retries = 0

    while True:
        # 🔹 스크롤 다운
        driver.find_element(By.TAG_NAME, "body").send_keys(Keys.END)
        time.sleep(scroll_pause_time)

        # 🔹 새 이미지 갱신 확인
        links = driver.find_elements(By.CSS_SELECTOR, "a.sdms-image-result")

        print(f"현재 {len(links)}개의 이미지 감지됨...")

        # 1️⃣ 충분히 모이면 중단
        if len(links) >= limit:
            print(f"✅ {limit}개 이상 로드됨, 스크롤 중단")
            break

        # 2️⃣ 더 이상 추가 안 생기면 3번 시도 후 중단
        new_height = driver.execute_script("return document.body.scrollHeight")
        if new_height == last_height:
            retries += 1
            if retries >= 3:
                print("⚠️ 더 이상 새로운 이미지가 로드되지 않아 중단합니다.")
                break
        else:
            retries = 0
        last_height = new_height

    # 🔹 로드 완료 후 다시 links 갱신 (스크롤 후 최종 리스트)
    links = driver.find_elements(By.CSS_SELECTOR, "a.sdms-image-result")
    
    # 결과가 없으면 종료
    if not links:
        driver.quit()
        return [
            {
                "image_url": None,
                "alt": None,
                "description": None,
                "error": f"Wikimedia에서 '{keyword}' 결과 없음",
            }
        ]

    for idx, link in enumerate(links[:limit], start=3):
        # 썸네일 정보 추출
        try:
            img = link.find_element(By.TAG_NAME, "img")
            image_url = img.get_attribute("src")
            alt = img.get_attribute("alt")
        except Exception:
            image_url = None
            alt = None

        # 썸네일 클릭 (팝업 열기)
        link.click()
        time.sleep(1) # 팝업 로딩 대기

        # 팝업에서 상세 설명 추출
        try:
            desc_elem = WebDriverWait(driver, 5).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, ".sdms-quick-view__description")
                )
            )
            description = desc_elem.text.strip()
        except Exception:
            description = "(설명 없음)"
            
        # 팝업 닫기 (새로운 링크를 클릭하면 팝업이 자동 갱신되므로 닫는 로직 생략 가능하지만, 안정성을 위해 추가할 수 있음)
        # 팝업 닫는 버튼 CSS: .sdms-quick-view-close

        results.append(
            {
                "id": idx,
                "description": description,
                "alt": alt,
                "image_url": image_url,
            }
        )

    driver.quit()
    return results