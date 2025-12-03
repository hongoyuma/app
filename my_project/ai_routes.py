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


def _get_code_purpose(code: str) -> str:
    """コードの目的を判定して説明文を生成"""
    code_lower = code.lower()
    
    # アルゴリズムの判定
    if "fibonacci" in code_lower:
        return "フィボナッチ数列を計算する再帰関数"
    elif any(kw in code_lower for kw in ["bubble_sort", "bubble sort"]):
        return "バブルソートで配列をソートする関数"
    elif any(kw in code_lower for kw in ["quick_sort", "quick sort"]):
        return "クイックソートで配列をソートする関数"
    elif any(kw in code_lower for kw in ["merge_sort", "merge sort"]):
        return "マージソートで配列をソートする関数"
    elif any(kw in code_lower for kw in ["binary_search", "binary search"]):
        return "二分探索で要素を探索する関数"
    elif any(kw in code_lower for kw in ["linear_search", "linear search"]):
        return "線形探索で要素を探索する関数"
    elif "[" in code and " for " in code and "]" in code:
        return "リスト内包表記でリストを生成する処理"
    elif "dict" in code_lower or ("'" in code and "[" in code and "]" in code):
        return "辞書を操作して値を取得・更新する処理"
    elif "factorial" in code_lower:
        return "階乗を計算する再帰関数"
    elif "prime" in code_lower:
        return "素数判定を行う関数"
    else:
        return "Pythonコード処理"


def _generate_python_quiz(code: str, n: int) -> List[dict]:
    """Pythonコードのクイズを生成（コマンド判定形式）"""
    quiz = []
    try:
        code_purpose = _get_code_purpose(code)
        
        # コード内容の一部を示すスニペット
        lines = code.split('\n')
        snippet = '\n'.join(lines[:min(3, len(lines))])
        if len(lines) > 3:
            snippet += "\n..."
        
        # メインクイズ：このコードの目的は何か
        main_quiz = {
            "type": "mcq",
            "question": f"次のコードの目的は何ですか？\n\n{snippet}",
            "answer": code_purpose,
            "choices": [code_purpose]  # 正解を先に入れる
        }
        
        # 選択肢を生成（正解を除く候補から選ぶ）
        other_choices = [
            "ソート処理（クイックソート）",
            "探索処理（二分探索）",
            "データ変換（リスト内包表記）",
            "再帰処理（階乗計算）",
            "素数判定処理",
            "文字列処理",
            "ファイル入出力",
            "グラフアルゴリズム（DFS/BFS）",
            "動的計画法",
            "文字列検索（正規表現）",
            "リストのフィルタリング",
            "辞書操作",
        ]
        
        # 正解以外の選択肢から8個をランダムに選ぶ
        import random
        random.seed(hash(code) % 2**32)  # コードが同じなら同じ選択肢になるように
        other_choices_selected = random.sample(
            [c for c in other_choices if c != code_purpose],
            min(8, len(other_choices))
        )
        
        main_quiz["choices"] = main_quiz["choices"] + other_choices_selected
        # 選択肢をシャッフル
        random.shuffle(main_quiz["choices"])
        
        quiz.append(main_quiz)
        
        # 副問題：コードの特性を答える問題（複数問生成）
        tree = ast.parse(code)
        funcs = [node.name for node in tree.body if isinstance(node, ast.FunctionDef)]
        has_recursion = any(
            isinstance(child, ast.Call) and 
            isinstance(child.func, ast.Name) and 
            child.func.id == func.name
            for func in [n for n in tree.body if isinstance(n, ast.FunctionDef)]
            for child in ast.walk(func)
        )
        
        # 副問題1：関数名穴埋め（あれば）
        if funcs and len(quiz) < n:
            func_name = funcs[0]
            blank_code = code.replace(func_name, "________")
            first_line = blank_code.split('\n')[0]
            quiz.append({
                "type": "fill",
                "question": f"このコードの関数名として正しいものは？\n\n{first_line}",
                "answer": func_name,
                "hint": "関数定義の部分"
            })
        
        # 副問題2：コード特性（再帰、ループなど）
        if has_recursion and len(quiz) < n:
            quiz.append({
                "type": "mcq",
                "question": "このコードで使用されている処理方式は？",
                "choices": ["再帰処理", "ループ処理", "並列処理", "非同期処理"],
                "answer": "再帰処理"
            })
        
        return quiz[:n]
    except Exception as e:
        return []


@router.post("/generate_quiz")
async def generate_quiz(payload: CodePayload):
    code = payload.code
    n = max(1, min(10, payload.n_questions or 3))
    
    # Pythonコードを先に検出（LLMより優先）
    is_python = re.search(r"^\s*(def|class|import|from|if __name__|async def|@)", code, re.MULTILINE) is not None
    
    if is_python:
        # Pythonコードは専用ロジックで処理
        python_quiz = _generate_python_quiz(code, n)
        if python_quiz:
            return {"quiz": python_quiz}
    
    # LLM でクイズ生成を試みる（Pythonコード以外）
    try:
        prompt = f"""次のコードに関する日本語クイズを{n}問生成してください。
JSON形式で以下のいずれかのフォーマットで返してください：
{{
  "type": "fill",
  "question": "穴埋め問題の質問",
  "answer": "答え",
  "hint": "ヒント"
}} または {{
  "type": "mcq",
  "question": "選択肢問題の質問",
  "choices": ["選択肢1", "選択肢2", "選択肢3", "選択肢4"],
  "answer": "正解の選択肢"
}}

コード:
{code}

JSONの配列のみを返してください（他のテキストは含めないでください）。"""
        llm_resp = ai_client.call_llm(prompt)
        if llm_resp and llm_resp.strip().startswith("["):
            import json
            try:
                data = json.loads(llm_resp)
                if isinstance(data, list) and len(data) > 0:
                    return {"quiz": data[:n]}
            except Exception:
                pass
    except Exception:
        pass

    # 最終フォールバック: 汎用クイズ
    fallback_quiz = [
        {
            "type": "mcq",
            "question": "このコードの主な目的は？",
            "choices": ["データ処理", "計算", "制御処理", "入出力"],
            "answer": "計算"
        },
        {
            "type": "fill",
            "question": "コードの最初の単語は？",
            "answer": code.split()[0] if code.split() else "code",
            "hint": "コードの先頭を見てください"
        },
        {
            "type": "mcq",
            "question": "このコードの行数は？",
            "choices": [f"{len(code.splitlines())}行", f"{len(code.splitlines())+1}行", f"{len(code.splitlines())-1}行", "不明"],
            "answer": f"{len(code.splitlines())}行"
        }
    ]
    return {"quiz": fallback_quiz[:n]}
