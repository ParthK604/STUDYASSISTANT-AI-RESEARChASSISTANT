#!/bin/sh
set -eu

bucket="studyai-uploads"

if awslocal s3api head-bucket --bucket "$bucket" >/dev/null 2>&1; then
    echo "S3 bucket already exists: $bucket"
else
    awslocal s3api create-bucket --bucket "$bucket"
    echo "Created S3 bucket: $bucket"
fi
