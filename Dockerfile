FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple

# 复制代码
COPY . .

# 创建数据目录
RUN mkdir -p ./data

# 暴露端口（Railway 会通过 PORT 环境变量指定实际端口）
EXPOSE 8000

# 启动命令（Railway 自动设置 PORT 环境变量）
CMD ["python", "app.py"]
