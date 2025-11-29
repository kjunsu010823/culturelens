# utils/s3.py

import boto3
import uuid
from fastapi import UploadFile
from botocore.exceptions import ClientError # ClientError 임포트 추가
from config import settings
from typing import Optional

s3 = boto3.client(
    "s3",
    aws_access_key_id=settings.aws_access_key_id,
    aws_secret_access_key=settings.aws_secret_access_key,
    region_name=settings.aws_region,
)
S3_BUCKET_NAME = settings.aws_s3_bucket_name

# 💡 [수정] 객체 키를 받아 Presigned URL을 생성하는 함수로 변경
def get_s3_public_url(object_key: str) -> str:
    """
    S3 객체 키를 받아 임시 접근 가능한 Presigned URL을 생성합니다.
    (현재 버킷이 Private이므로 이 방식을 사용합니다.)
    """
    if not object_key or object_key.startswith(('http://', 'https://')):
        return object_key # 이미 URL이면 그대로 반환

    try:
        url = s3.generate_presigned_url(
            ClientMethod='get_object',
            Params={'Bucket': S3_BUCKET_NAME, 'Key': object_key},
            ExpiresIn=3600 # 1시간 (만료 시간 설정, 필요에 따라 조정 가능)
        )
        return url
    except ClientError as e:
        print(f"Error generating Presigned URL for {object_key}: {e}")
        # 실패 시에는 원본 키를 반환
        return object_key
    except Exception as e:
        # 기타 오류 처리
        return object_key


def upload_to_s3(file: UploadFile, content_type: str = None) -> str:
    """AWS S3에 파일을 업로드하고 파일 URL을 반환합니다."""
    filename = f"{uuid.uuid4()}-{file.filename}"
    s3_key = f"upload/survey/{filename}"
    
    # 참고: Private 버킷이므로 'public-read' ACL은 무시되거나 에러를 유발할 수 있으나,
    # 기존 코드를 유지하고 버킷 정책으로 접근을 제어하도록 합니다.
    s3.upload_fileobj(
        file.file,
        settings.aws_s3_bucket_name,
        s3_key,
        ExtraArgs={"ACL": "public-read", "ContentType": content_type or file.content_type},
    )

    # 💡 [참고] DB에는 객체 키(s3_key)를 저장해야 get_s3_public_url 함수가 작동합니다.
    #        현재 코드는 URL을 반환하므로, DB 저장 값에 따라 수정이 필요할 수 있습니다.
    #        여기서는 기존 로직대로 URL을 반환합니다.
    return f"https://culturelens.cloud/upload/survey/{filename}"

def upload_local_file_to_s3(file_path: str, filename: str, content_type: str = None) -> str:
    """로컬 파일을 S3에 업로드하고 파일 URL을 반환합니다."""
    with open(file_path, "rb") as f:
        s3_filename = f"{uuid.uuid4()}-{filename}"
        s3_key = f"upload/survey/{s3_filename}"
        
        s3.upload_fileobj(
            f,
            settings.aws_s3_bucket_name,
            s3_key,
            ExtraArgs={"ACL": "public-read", "ContentType": content_type},
        )
        return f"https://culturelens.cloud/upload/survey/{s3_filename}"