import os
import boto3
from botocore.exceptions import NoCredentialsError, ClientError
from app.config import settings

class S3Service:
    def __init__(self):
        self.s3 = None
        if settings.AWS_ACCESS_KEY_ID and settings.AWS_SECRET_ACCESS_KEY:
            self.s3 = boto3.client(
                "s3",
                aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
                aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
                region_name=settings.AWS_REGION
            )
            self.bucket_name = settings.S3_BUCKET_NAME
        else:
            print("WARNING: AWS S3 credentials not provided. Falling back to local file storage.")
            self.local_dir = "uploads"
            os.makedirs(self.local_dir, exist_ok=True)

    def upload_file(self, file_content: bytes, file_name: str, folder: str = "papers") -> dict:
        """
        Uploads a file to AWS S3 (or local storage if S3 credentials are not set).
        Returns a dict with 's3_key' and 's3_url'.
        """
        s3_key = f"{folder}/{file_name}"
        
        if self.s3:
            try:
                self.s3.put_object(
                    Bucket=self.bucket_name,
                    Key=s3_key,
                    Body=file_content,
                    ContentType="application/pdf"
                )
                # S3 url construction
                s3_url = f"https://{self.bucket_name}.s3.{settings.AWS_REGION}.amazonaws.com/{s3_key}"
                return {"s3_key": s3_key, "s3_url": s3_url}
            except ClientError as e:
                print(f"S3 upload error: {e}")
                raise e
        else:
            # Local fallback storage
            local_path = os.path.join(self.local_dir, file_name)
            with open(local_path, "wb") as f:
                f.write(file_content)
            # Use relative URL or absolute path for local url
            return {"s3_key": s3_key, "s3_url": local_path}

    def delete_file(self, s3_key: str):
        """
        Deletes a file from AWS S3 or local storage.
        """
        if self.s3:
            try:
                self.s3.delete_object(Bucket=self.bucket_name, Key=s3_key)
            except ClientError as e:
                print(f"S3 delete error: {e}")
        else:
            # Local delete
            file_name = s3_key.split("/")[-1]
            local_path = os.path.join(self.local_dir, file_name)
            if os.path.exists(local_path):
                os.remove(local_path)

s3_service = S3Service()
