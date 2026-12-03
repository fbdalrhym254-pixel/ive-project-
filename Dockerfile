# نستخدم نسخة بايثون خفيفة
FROM python:3.11-slim

# نضيف أدوات البناء عشان pydantic يشتغل
RUN apt-get update && apt-get install -y build-essential libffi-dev python3-dev gcc cargo

# نسخ الملفات
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# نسخ الكود
COPY . .

# فتح المنفذ
EXPOSE 7860

# تشغيل السيرفر
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860"]
