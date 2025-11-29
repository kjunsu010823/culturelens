# utils/mcp/database.py

import os
import csv
import boto3
import sqlite3
import hashlib
import requests
from botocore.exceptions import NoCredentialsError, ClientError

# ✅ 수정된 부분: config.py에서 settings 가져오기
# (프로젝트 루트에서 실행된다고 가정)
try:
    from config import settings
except ImportError:
    # 만약 경로 문제로 실패하면 상위 폴더를 참조하도록 시도 (테스트용)
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from config import settings

def upload_image_to_s3(results):
    """
    S3에 이미지를 업로드하고, 결과 리스트의 각 항목에 S3 객체 키를 추가하여 반환합니다.
    """
    
    try:
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=settings.aws_access_key_id,          # 표준 명칭 사용
            aws_secret_access_key=settings.aws_secret_access_key,  # 표준 명칭 사용
            region_name=settings.aws_region,
        )
        BUCKET_NAME = settings.aws_s3_bucket_name
    except Exception as e:
        print(f"⚠️ AWS 설정 로드 실패: {e}")
        # 설정 실패 시, S3 키가 없는 원본 리스트 반환
        return results 

    upload_count = 0
    updated_results = []

    for r in results:
        # 이미지 URL이 없으면 건너뛰고, 원본 결과를 새 리스트에 추가
        if not r.get("image_url"):
            updated_results.append(r)
            continue

        try:
            # 1. 이미지 다운로드
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/120.0.0.0 Safari/537.36"
                )
            }
            response = requests.get(r.get("image_url"), headers=headers, timeout=10)
            response.raise_for_status()
            image_bytes = response.content
            
            # 2. S3 키 생성
            id = r.get("id")
            query = r.get("query")
            search_id = make_search_id(query)
            file_name = f"{query}_{id}.jpg"
            s3_key = f"{search_id}/{file_name}" # S3 객체 키

            # 3. S3 업로드
            s3_client.put_object(
                Bucket=BUCKET_NAME,
                Key=s3_key,
                Body=image_bytes,
                ContentType="image/jpeg",
            )
            
            # 💡 [핵심 추가] 결과 딕셔너리에 S3 키 저장
            r["s3_key"] = s3_key
            updated_results.append(r)
            upload_count += 1
            
        except Exception as e:
            print(f"이미지 다운로드/업로드 실패 ({r.get('query')}): {e}")
            updated_results.append(r) # 실패한 경우, S3 키가 없는 원본 결과를 추가

    print(f"총 {upload_count}개의 이미지 S3 업로드 완료")
    # 💡 [수정] S3 키가 포함된 업데이트된 리스트 반환
    return updated_results 


def save_results_to_csv(results):
    """크롤링 결과를 CSV 형태로 저장 (S3 키는 CSV에 포함하지 않음)"""
    # backend_server/results 폴더에 저장되도록 경로 조정
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    results_dir = os.path.join(base_dir, "results")
    
    os.makedirs(results_dir, exist_ok=True)
    csv_path = os.path.join(results_dir, "results.csv")

    fieldnames = [
        "id",
        "query",
        "search_id",
        "source",
        "description",
        "alt",
        "image_url",
    ]
    write_header = not os.path.exists(csv_path)

    with open(csv_path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if write_header:
            writer.writeheader()

        for item in results:
            query = item.get("query")
            writer.writerow(
                {
                    "id": item.get("id"),
                    "query": query,
                    "search_id": make_search_id(query),
                    "source": item.get("source"),
                    "description": (item.get("description") or "").strip()[:200],
                    "alt": item.get("alt", ""),
                    "image_url": item.get("image_url", ""),
                    # 's3_key'는 CSV에 저장하지 않음
                }
            )

    print(f"✅ CSV 파일에 {len(results)}개 결과가 추가되었습니다.")


def save_results_to_db(results):
    """
    SQLite DB에 S3 키까지 포함하여 저장합니다.
    (results 리스트에는 upload_image_to_s3 함수에 의해 's3_key' 필드가 추가되어 있어야 합니다.)
    """
    # SQLite DB도 프로젝트 루트에 생성되도록 경로 지정
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(base_dir, "crawler_results.db")

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 테이블 생성 (S3 키 필드 추가)
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query TEXT,
            search_id INTEGER,
            source TEXT,
            description TEXT,
            alt TEXT,
            image_url TEXT,
            s3_key TEXT,  -- 💡 [추가] S3 키 저장 필드
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    for item in results:
        query = item.get("query")
        search_id = make_search_id(query)
        source = item.get("source")
        description = (item.get("description") or "").strip()
        alt = (item.get("alt") or "").strip()
        image_url = item.get("image_url")
        s3_key = item.get("s3_key", "") # 💡 [추가] S3 키 가져오기

        cur.execute(
            """
            INSERT INTO results (query, search_id, source, description, alt, image_url, s3_key)
            VALUES (?, ?, ?, ?, ?, ?, ?) 
            """,
            (query, search_id, source, description, alt, image_url, s3_key), # 💡 [수정] s3_key 값 추가
        )

    conn.commit()
    conn.close()
    print(f"✅ {len(results)}개의 결과가 DB(SQLite)에 저장되었습니다.")


# 💡 [추가] SQLite DB에서 S3 키를 포함하여 조회하는 함수
def get_all_crawler_results_from_sqlite():
    """
    SQLite DB에서 AI 평가에 필요한 쿼리, 캡션(description), S3 키를 조회합니다.
    (S3 키가 존재하는 레코드만 반환)
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(base_dir, "crawler_results.db")
    
    if not os.path.exists(db_path):
        return []

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    
    # query, description, s3_key를 조회하고, s3_key가 NULL이 아닌 레코드만 필터링
    cur.execute(
        "SELECT query, description, s3_key FROM results WHERE s3_key IS NOT NULL ORDER BY id ASC"
    )
    rows = cur.fetchall()
    conn.close()

    results = []
    for row in rows:
        results.append({
            "query": row[0],        # MySQL의 category, country로 활용 가능
            "caption": row[1],      # AI 평가에 사용할 캡션 (description 필드 사용)
            "s3_key": row[2]        # S3 객체 키
        })
    
    return results


def make_search_id(query: str) -> int:
    """SHA256 기반 안정 해시 → 앞 8자리만 int로 변환"""
    if not query:
        return 0
    h = hashlib.sha256(query.encode("utf-8")).hexdigest()
    return int(h[:8], 16)


# DB 보기
def show_all_results():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(base_dir, "crawler_results.db")
    
    if not os.path.exists(db_path):
        print("⚠️ DB 파일이 없습니다.")
        return

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    # 💡 [수정] s3_key도 조회하도록 쿼리 수정
    cur.execute(
        "SELECT id, query, search_id, source, description, alt, image_url, s3_key, created_at FROM results ORDER BY id DESC"
    )
    rows = cur.fetchall()
    conn.close()

    if not rows:
        print("⚠️ 저장된 결과가 없습니다.")
        return

    print("\n=== 저장된 결과 목록 ===")
    for row in rows:
        desc_short = row[4][:30] + "..." if row[4] else ""
        s3_status = "✅" if row[7] else "❌" # row[7]이 s3_key
        print(
            f"ID: {row[0]} | Query: {row[1]} | Source: {row[3]} | Desc: {desc_short} | S3: {s3_status}"
        )
    print("=============================================\n")


# DB 비우기
def clear_all_results():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    db_path = os.path.join(base_dir, "crawler_results.db")
    
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("DELETE FROM results")
    conn.commit()
    conn.close()
    print("✅ 모든 데이터가 삭제되었습니다.")

if __name__ == "__main__":
    show_all_results()

