from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional

from pygments.lexers import guess_lexer, ClassNotFound
import re
import ast

import ai_client

router = APIRouter(prefix="/ai")


class CodePayload(BaseModel):
    code: str
    language: Optional[str] = None
    n_questions: Optional[int] = 3


def _detect_code_characteristics(code: str) -> List[str]:
    """コード特性を検出"""
    characteristics = []
    
    # 再帰検出：関数定義内に同じ関数名の呼び出しを検出
    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                func_name = node.name
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if isinstance(child.func, ast.Name) and child.func.id == func_name:
                            characteristics.append("recursive")
                            break
    except Exception:
        pass
    
    # ソートアルゴリズム検出
    if re.search(r'(sort|bubble|quick|merge|heap|sorted\()', code, re.IGNORECASE):
        characteristics.append("sorting")
    
    # 探索アルゴリズム検出
    if re.search(r'\b(search|binary|linear|dfs|bfs|dijkstra)\b', code, re.IGNORECASE):
        characteristics.append("search")
    
    # データ構造検出
    if re.search(r'\b(list|dict|set|queue|stack|heap|tree|graph|node)\b', code, re.IGNORECASE):
        characteristics.append("datastructure")
    
    # 文字列操作検出
    if re.search(r'\b(split|join|replace|substring|regex|match)\b', code, re.IGNORECASE):
        characteristics.append("string-manipulation")
    
    # 数学・計算検出
    if re.search(r'\b(math|factorial|fibonacci|prime|gcd|lcm)\b', code, re.IGNORECASE):
        characteristics.append("math")
    
    # Web API / HTTP検出
    if re.search(r'\b(http|request|response|api|get|post|fetch|url|endpoint)\b', code, re.IGNORECASE):
        characteristics.append("webapi")
    
    # データベース検出
    if re.search(r'\b(sql|database|query|insert|select|update|delete|table|column|db)\b', code, re.IGNORECASE):
        characteristics.append("database")
    
    # 非同期処理検出
    if re.search(r'\b(async|await|promise|callback|thread|concurrent|parallel)\b', code, re.IGNORECASE):
        characteristics.append("async")
    
    # セキュリティ関連検出
    if re.search(r'\b(hash|encrypt|decrypt|token|password|auth|ssl|jwt|crypto)\b', code, re.IGNORECASE):
        characteristics.append("security")
    
    # ファイル操作検出
    if re.search(r'\b(open|read|write|file|io|stream|buffer)\b', code, re.IGNORECASE):
        characteristics.append("file-io")
    
    # 例外処理検出
    if re.search(r'\b(try|except|catch|throw|error|exception)\b', code, re.IGNORECASE):
        characteristics.append("error-handling")
    
    # オブジェクト指向検出
    if re.search(r'\b(class|def|self|__init__|inherit|polymor)\b', code, re.IGNORECASE):
        characteristics.append("oop")
    
    return characteristics


@router.post("/auto_tag")
async def auto_tag(payload: CodePayload):
    code = payload.code
    tags: List[str] = []
    # Try LLM first
    try:
        prompt = f"Detect programming language(s) and code characteristics and return a JSON array of tags (short names) for this code:\n\n{code}\n\nOutput only JSON array." 
        llm_resp = ai_client.call_llm(prompt)
        if llm_resp and llm_resp.strip().startswith("["):
            # naive parse
            import json
            try:
                tags = json.loads(llm_resp)
                if isinstance(tags, list):
                    return {"tags": tags}
            except Exception:
                pass
    except Exception:
        pass

    # Fallback: use pygments + characteristic detection
    try:
        lexer = guess_lexer(code)
        lang = lexer.name
        tags = [lang]
    except ClassNotFound:
        # heuristic: look for language-specific tokens
        if re.search(r"\b(def|import|from)\b", code):
            tags = ["Python"]
        elif re.search(r"#include|std::", code):
            tags = ["C++"]
        elif re.search(r"function\s+\w+|console.log", code):
            tags = ["JavaScript"]
        else:
            tags = ["Unknown"]
    
    # コード特性を追加
    characteristics = _detect_code_characteristics(code)
    tags.extend(characteristics)
    
    # 重複を除去
    tags = list(dict.fromkeys(tags))

    return {"tags": tags}


def _python_explain(code: str) -> str:
    """Pythonコードの詳細説明を生成"""
    try:
        tree = ast.parse(code)
        doc = []
        
        # 関数を抽出
        funcs = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        if funcs:
            doc.append(f"【関数】{', '.join(funcs)}")
        
        # クラスを抽出
        classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        if classes:
            doc.append(f"【クラス】{', '.join(classes)}")
        
        # インポートを抽出
        imports = []
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(f"{node.module}")
        if imports:
            doc.append(f"【インポート】{', '.join(imports)}")
        
        # コード行数
        doc.append(f"【行数】{len(code.splitlines())}行")
        
        # 再帰検出
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if isinstance(child.func, ast.Name) and child.func.id == node.name:
                            doc.append(f"【特性】再帰関数")
                            break
        
        result = "\n".join([d for d in doc if d])
        return result if result else "Pythonコード: 詳細な構造を解析できませんでした。"
    except Exception as e:
        return f"Pythonコードのパースに失敗: {str(e)}"


@router.post("/explain")
async def explain(payload: CodePayload):
    code = payload.code
    
    # LLM で説明を試みる
    try:
        prompt = f"次のコードを日本語で簡潔に説明してください。目的、処理内容、使用する関数やライブラリを含めてください：\n\n{code}\n\n日本語で回答してください。" 
        llm_resp = ai_client.call_llm(prompt)
        if llm_resp and llm_resp.strip():
            return {"explanation": llm_resp}
    except Exception:
        pass

    # 最初にPythonの特徴的なキーワードをチェック（より厳密に）
    is_python = False
    if re.search(r"^\s*(def|class|import|from|if __name__|async def|@)", code, re.MULTILINE):
        is_python = True
    
    if is_python:
        return {"explanation": _python_explain(code)}
    
    # 言語判別（Pygments）
    detected_lang = None
    try:
        lexer = guess_lexer(code)
        detected_lang = lexer.name
    except ClassNotFound:
        detected_lang = None
    
    # キーワードから推定
    if not detected_lang:
        if re.search(r"\b(def|import|from|class)\b", code):
            detected_lang = "Python"
        elif re.search(r"#include|std::|void\s+\w+", code):
            detected_lang = "C++"
        elif re.search(r"function\s+\w+|const\s+\w+|console\.log", code):
            detected_lang = "JavaScript"
        elif re.search(r"public\s+class|import\s+java|System\.out", code):
            detected_lang = "Java"
        else:
            detected_lang = "Unknown"
    
    # 言語別の詳細説明
    if detected_lang and ("Python" in detected_lang or is_python):
        return {"explanation": _python_explain(code)}
    elif detected_lang and "JavaScript" in detected_lang:
        return {"explanation": f"【JavaScript】\n言語: JavaScript\n行数: {len(code.splitlines())}行\n\nコード構造の分析:\n{code[:200]}..."}
    elif detected_lang and ("C++" in detected_lang or "C" in detected_lang):
        return {"explanation": f"【C/C++】\n言語: {detected_lang}\n行数: {len(code.splitlines())}行"}
    else:
        # 汎用的な説明
        return {
            "explanation": f"【言語】{detected_lang}\n【行数】{len(code.splitlines())}行\n\n【コード内容】\nコード長が短いため、簡易分析を行いました。\nキーワードを確認して、処理内容を判断してください。"
        }


@router.post("/generate_quiz")
async def generate_quiz(payload: CodePayload):
    code = payload.code
    n = max(1, min(20, payload.n_questions or 10))  # デフォルト10問、最大20問
    
    # 入力問題と選択問題の数を計算（入力問題2割、選択問題8割）
    num_input = max(1, n // 5)  # 20%
    num_mcq = n - num_input  # 80%
    last_exception_msg = None
    
    # LLMでクイズ生成を試みる
    try:
        prompt = f"""以下のコードプログラム全体に対して、{n}個の異なるクイズをJSON形式で生成してください。

【問題配分】
- 入力問題（type: input）: 約{num_input}問
- 選択問題（type: mcq）: 約{num_mcq}問

【重要】必ずJSON配列のみを返してください。説明や他のテキストは含めないでください。マークダウンフォーマットも不要です。

【問題形式】
入力問題：{{"type": "input", "question": "...", "answer": "...", "explanation": "..."}}
選択問題：{{"type": "mcq", "question": "...", "choices": ["選択肢1", "選択肢2", "選択肢3", "選択肢4", "選択肢5", "選択肢6"], "answer": "正解", "explanation": "..."}}

【コード全体】
{code}

【指示】
- コード全体の構造、ロジック、処理フローを理解しているか確認する多様な問題を作成してください
- 各行の処理や関数の役割、条件分岐、ループなど異なる観点から出題してください
- 同じ内容の質問を避け、できるだけ多くの異なる要素をカバーしてください
- 汎用的な「このコードの目的は何か」のような質問は避ける
- コード内の具体的な関数名、変数名、メソッド、戻り値、条件式などに基づいた問題にする
- 各問題に簡潔な解説(explanation)を付けてください

【出力】JSON配列のみ。{n}個の問題を返してください。```jsonなどのマークダウンラッパーは付けないでください："""
        
        llm_resp = ai_client.call_llm(prompt)

        if llm_resp and llm_resp.strip():
            import json
            try:
                # JSON部分を抽出
                resp_text = llm_resp.strip()
                # マークダウンコード記号を除去（複数囲みを考慮）
                if resp_text.startswith("```"):
                    parts = resp_text.split("```")
                    resp_text = parts[1] if len(parts) > 1 else resp_text
                    if resp_text.startswith("json"):
                        resp_text = resp_text[4:]

                # 念のため JSON 配列の開始/終了を探す
                start_idx = resp_text.find('[')
                end_idx = resp_text.rfind(']')
                if start_idx != -1 and end_idx != -1:
                    resp_text = resp_text[start_idx:end_idx+1]

                resp_text = resp_text.strip()

                # JSON の解析を試みる
                data = json.loads(resp_text)
                if isinstance(data, list) and len(data) > 0:
                    # 各クイズのバリデーション
                    valid_quizzes = []
                    for quiz in data:
                        if quiz.get("type") in ["input", "mcq"] and quiz.get("question") and quiz.get("answer"):
                            valid_quizzes.append(quiz)
                    if valid_quizzes:
                        return {"quiz": valid_quizzes[:n]}
            except json.JSONDecodeError as je:
                print(f"JSON解析エラー: {str(je)}")
                print(f"応答テキスト: {llm_resp[:300]}")
            except Exception as parse_err:
                print(f"パース中のエラー: {str(parse_err)}")
    except Exception as e:
        import traceback
        print(f"Error generating quiz: {str(e)}")
        traceback.print_exc()

    # クイズの生成に失敗した場合のエラーレスポンス
    return {"error": "クイズの生成に失敗しました。別の操作を試してください。", "quiz": []}


@router.post("/test_ai")
async def test_ai(payload: CodePayload):
    """AIが正常に動作しているかテストするエンドポイント"""
    try:
        test_prompt = "テストです。JSONで{\"status\": \"ok\"}のみを返してください。"
        llm_resp = ai_client.call_llm(test_prompt)
        if llm_resp:
            return {"status": "ok", "response": llm_resp}
        else:
            return {"status": "error", "message": "AIからの応答がありません"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

