# utils/zipper.py

import io
import zipfile
import csv
import json
from typing import List, Dict, Any
from utils.s3 import s3 # S3 클라이언트 (utils/s3.py에서 정의된 것을 임포트)
from config import settings
from models.crawler import CrawlerData # 모델 임포트

S3_BUCKET_NAME = settings.aws_s3_bucket_name

def create_metadata_file(data: List[Dict[str, Any]], file_format: str) -> io.BytesIO:
    """메타데이터 리스트를 CSV 또는 JSON 파일로 변환하여 메모리 스트림으로 반환합니다."""
    output = io.StringIO()

    if file_format == 'csv':
        fieldnames = [
            'id', 'image_url', 'text_caption', 'score_a', 'score_c', 
            'country', 'category', 'crawled_at'
        ]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(data)
        
    elif file_format == 'json':
        json.dump(data, output, indent=4)
        
    # 메모리 스트림을 바이트로 변환하여 반환
    return io.BytesIO(output.getvalue().encode('utf-8'))


def create_download_zip(data_list: List[CrawlerData], file_format: str) -> io.BytesIO:
    """
    CrawlerData 리스트를 받아 S3 이미지와 메타데이터를 포함하는 ZIP 파일을 메모리에 생성합니다.
    """
    zip_buffer = io.BytesIO()
    
    # 데이터를 Dict 형태로 변환하여 메타데이터 파일 생성에 사용
    metadata_list = [
        {
            'id': item.id,
            'image_url': item.image_url,
            'text_caption': item.text_caption,
            'score_a': item.score_a,
            'score_c': item.score_c,
            'country': item.country,
            'category': item.category,
            'crawled_at': item.crawled_at.isoformat() if item.crawled_at else None
        } for item in data_list
    ]

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        
        # 1. 메타데이터 파일 생성 및 ZIP에 추가
        metadata_stream = create_metadata_file(metadata_list, file_format)
        zip_file.writestr(f"metadata.{file_format}", metadata_stream.getvalue())

        # 2. S3 이미지 다운로드 및 ZIP에 추가
        for item in data_list:
            if not item.image_url:
                continue

            # S3 객체 키 (DB에 저장된 image_url이 키여야 함)
            object_key = item.image_url 
            
            try:
                # S3로부터 이미지 파일 내용(바이너리)을 다운로드
                s3_object = s3.get_object(Bucket=S3_BUCKET_NAME, Key=object_key)
                image_data = s3_object['Body'].read()
                
                # ZIP 파일 내부에 저장될 파일명 지정 (예: 1_비빔밥_1.jpg)
                # 객체 키를 파일명으로 사용하거나, 일련번호를 붙여 사용
                file_name_in_zip = f"{item.id}_{object_key.split('/')[-1]}"
                
                # ZIP 파일에 이미지 데이터 추가
                zip_file.writestr(file_name_in_zip, image_data)
                
            except Exception as e:
                print(f"S3 이미지 다운로드 실패 ({object_key}): {e}")
                # 다운로드 실패 시 해당 파일은 ZIP에서 제외
                continue

    zip_buffer.seek(0)
    return zip_buffer