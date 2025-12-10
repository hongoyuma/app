#!/bin/bash

# APIキーが設定されていない場合、ここで設定できます
# export GEMINI_API_KEY="your-api-key-here"

# 環境変数が設定されているか確認
if [ -z "$GEMINI_API_KEY" ]; then
    echo "警告: GEMINI_API_KEY環境変数が設定されていません"
    echo "設定方法: export GEMINI_API_KEY=your-api-key"
else
    echo "GEMINI_API_KEYが設定されています"
fi

# サーバー起動
python3 ./server.py
