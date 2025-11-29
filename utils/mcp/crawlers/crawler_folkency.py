import time
import urllib.parse
import re
from selenium import webdriver
from selenium.webdriver.chrome.options import Options # Options만 가져옵니다
# from selenium.webdriver.chrome.service import Service # Service 및
# from webdriver_manager.chrome import ChromeDriverManager # ChromeDriverManager 제거
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def crawler_folkency(keyword: str):
    """한국민속대백과사전(folkency)에서 키워드를 검색하고 정보를 크롤링합니다."""
    encoded = urllib.parse.quote(keyword)  # 검색어 변환
    url = f"https://folkency.nfm.go.kr/search/{encoded}"  # folkency에서 검색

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
        # 컨테이너에 설치된 'chromium' 브라우저를 options와 함께 사용
        # Service(ChromeDriverManager().install()) 부분을 제거합니다.
        driver = webdriver.Chrome(options=options)
    except Exception as e:
        print(f"❌ WebDriver 초기화 실패: {e}")
        return [
            {
                "error": f"WebDriver 초기화 실패: {e}",
                "image_url": None,
                "description": "",
                "alt": None,
            }
        ]
        
    driver.get(url)
    time.sleep(2)

    titles = driver.find_elements(By.CSS_SELECTOR, "h3.tit")

    detail_url = None
    for idx, h3 in enumerate(titles, 1):
        raw_title = h3.text.strip()
        clean_title = re.sub(r"\(.*?\)", "", raw_title).strip()

        if clean_title.replace(" ", "") == keyword.replace(" ", ""):
            parent_a = h3.find_element(By.XPATH, "./ancestor::a")
            detail_url = parent_a.get_attribute("href")
            break

    if not detail_url:
        driver.quit()
        return [
            {
                "error": "Folkency에서 결과 없음",
                "image_url": None,
                "description": "",
                "alt": None,
            }
        ]

    driver.get(detail_url)
    time.sleep(2)

    try:
        # 이미지 URL이 'data-src' 속성에 있는 div.thumb 엘리먼트 대기
        img_elem = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div.thumb"))
        )
        image_url = img_elem.get_attribute("data-src")
        
        # 설명 텍스트가 표시될 때까지 대기
        desc_elem = WebDriverWait(driver, 10).until(
            EC.visibility_of_element_located((By.CSS_SELECTOR, "p.description"))
        )
        description = desc_elem.text.strip()
        
    except Exception as e:
        driver.quit()
        print(f"❌ 상세 페이지 크롤링 중 오류 발생: {e}")
        return [
            {
                "error": f"상세 페이지 크롤링 중 오류 발생: {e}",
                "image_url": None,
                "description": "",
                "alt": None,
            }
        ]

    driver.quit()

    # 이미지 URL이 'data-src'에 상대 경로로 제공될 경우 절대 경로로 변환이 필요할 수 있습니다.
    # 하지만 folkency는 대체로 완전한 URL을 제공하는 경향이 있어 현재는 생략합니다.
    
    return [
        {
            "id": 2,
            "description": description,
            "alt": None,  # folkency는 alt 없음
            "image_url": image_url,
        }
    ]


# if __name__ == "__main__":
#     test_keyword = input("검색어 입력: ")
#     print(f"\n[ 크롤러 테스트 시작: '{test_keyword}' ]\n")
#     results = crawler_folkency(test_keyword)

#     print("\n=== 크롤링 결과 ===")
#     for idx, item in enumerate(results, 1):
#         print(f"\n[{idx}]")
#         print(f"image_url: {item.get('image_url')}")
#         print(f"description: {item.get('description')[:100]}...")
#         print(f"error: {item.get('error')}")