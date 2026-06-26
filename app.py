"""할 일 관리 앱 (Streamlit 버전)

PRD 기능: 추가 / 수정 / 삭제 / 완료 체크 / 카테고리 분류(업무·개인·공부) / 필터 / 진행률
데이터 영속성: 브라우저 localStorage 대신 로컬 JSON 파일(todos.json)에 저장하여
              새로고침·재실행 후에도 데이터가 유지됩니다.
"""

import html
import json
import time
from pathlib import Path

import streamlit as st

# --- 설정 ---
DATA_FILE = Path(__file__).parent / "todos.json"

CATEGORY_LABELS = {"work": "업무", "personal": "개인", "study": "공부"}
CATEGORY_COLORS = {"work": "#3b82f6", "personal": "#8b5cf6", "study": "#f59e0b"}
VALID_CATEGORIES = list(CATEGORY_LABELS.keys())


# --- 저장 / 복원 ---
def load_todos():
    """JSON 파일에서 할 일을 불러온다. 손상/비어있어도 안전하게 빈 목록 반환."""
    try:
        if not DATA_FILE.exists():
            return []
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, list):
            return []
        # 항목 정규화: 필수 필드 보정, 잘못된 항목 제거
        normalized = []
        for t in data:
            if not isinstance(t, dict) or not isinstance(t.get("text"), str):
                continue
            normalized.append(
                {
                    "id": t["id"] if isinstance(t.get("id"), str) else create_id(),
                    "text": t["text"],
                    "category": t["category"] if t.get("category") in VALID_CATEGORIES else "personal",
                    "completed": bool(t.get("completed", False)),
                    "createdAt": t["createdAt"] if isinstance(t.get("createdAt"), (int, float)) else time.time(),
                }
            )
        return normalized
    except Exception as e:  # JSON 파싱 오류 등
        st.warning(f"할 일 데이터를 불러오지 못했습니다: {e}")
        return []


def save_todos():
    try:
        DATA_FILE.write_text(
            json.dumps(st.session_state.todos, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e:
        st.error(f"할 일 데이터를 저장하지 못했습니다: {e}")


def create_id():
    return f"{time.time_ns()}"


# --- 동작 (콜백) ---
def add_todo():
    text = st.session_state.get("new_text", "").strip()
    if not text:
        return  # 빈 값 무시
    st.session_state.todos.append(
        {
            "id": create_id(),
            "text": text,
            "category": st.session_state.get("new_category", "personal"),
            "completed": False,
            "createdAt": time.time(),
        }
    )
    save_todos()
    st.session_state.new_text = ""  # 입력창 비우기


def delete_todo(todo_id):
    st.session_state.todos = [t for t in st.session_state.todos if t["id"] != todo_id]
    if st.session_state.get("editing_id") == todo_id:
        st.session_state.editing_id = None
    save_todos()


def toggle_todo(todo_id):
    for t in st.session_state.todos:
        if t["id"] == todo_id:
            t["completed"] = bool(st.session_state.get(f"check_{todo_id}", t["completed"]))
            break
    save_todos()


def start_edit(todo_id):
    st.session_state.editing_id = todo_id


def cancel_edit():
    st.session_state.editing_id = None


def save_edit(todo_id):
    new_text = st.session_state.get(f"edit_text_{todo_id}", "").strip()
    if not new_text:
        return  # 빈 내용으로는 저장 불가
    for t in st.session_state.todos:
        if t["id"] == todo_id:
            t["text"] = new_text
            t["category"] = st.session_state.get(f"edit_cat_{todo_id}", t["category"])
            break
    st.session_state.editing_id = None
    save_todos()


def clear_completed():
    st.session_state.todos = [t for t in st.session_state.todos if not t["completed"]]
    save_todos()


# --- 초기화 ---
st.set_page_config(page_title="할 일 관리", page_icon="✅", layout="centered")

if "todos" not in st.session_state:
    st.session_state.todos = load_todos()
if "editing_id" not in st.session_state:
    st.session_state.editing_id = None

# --- 헤더 + 진행률 ---
st.title("✅ 할 일 관리")

todos = st.session_state.todos
total = len(todos)
done = sum(1 for t in todos if t["completed"])
percent = 0 if total == 0 else round(done / total * 100)

st.progress(percent / 100, text=f"진행률 {percent}%  ·  완료 {done} / {total}")

# --- 입력 영역 ---
with st.form("add_form", clear_on_submit=False):
    c1, c2, c3 = st.columns([5, 2, 1])
    with c1:
        st.text_input("할 일", key="new_text", placeholder="할 일을 입력하세요", label_visibility="collapsed")
    with c2:
        st.selectbox(
            "카테고리",
            options=VALID_CATEGORIES,
            format_func=lambda c: CATEGORY_LABELS[c],
            index=1,  # 기본값: 개인
            key="new_category",
            label_visibility="collapsed",
        )
    with c3:
        st.form_submit_button("추가", use_container_width=True, on_click=add_todo)

# --- 필터 ---
filter_options = ["all"] + VALID_CATEGORIES
selected_filter = st.radio(
    "필터",
    options=filter_options,
    format_func=lambda c: "전체" if c == "all" else CATEGORY_LABELS[c],
    horizontal=True,
    label_visibility="collapsed",
)

st.divider()

# --- 목록 ---
visible = [t for t in todos if selected_filter == "all" or t["category"] == selected_filter]

if not visible:
    st.info("할 일이 없습니다.")
else:
    for todo in visible:
        if st.session_state.editing_id == todo["id"]:
            # 편집 모드
            e1, e2, e3, e4 = st.columns([5, 2, 1, 1])
            with e1:
                st.text_input(
                    "내용", value=todo["text"], key=f"edit_text_{todo['id']}", label_visibility="collapsed"
                )
            with e2:
                st.selectbox(
                    "카테고리",
                    options=VALID_CATEGORIES,
                    format_func=lambda c: CATEGORY_LABELS[c],
                    index=VALID_CATEGORIES.index(todo["category"]),
                    key=f"edit_cat_{todo['id']}",
                    label_visibility="collapsed",
                )
            with e3:
                st.button("저장", key=f"save_{todo['id']}", use_container_width=True,
                          on_click=save_edit, args=(todo["id"],))
            with e4:
                st.button("취소", key=f"cancel_{todo['id']}", use_container_width=True,
                          on_click=cancel_edit)
        else:
            # 일반 행
            col_check, col_text, col_edit, col_del = st.columns([1, 6, 1, 1])
            with col_check:
                st.checkbox(
                    "완료", value=todo["completed"], key=f"check_{todo['id']}",
                    label_visibility="collapsed", on_change=toggle_todo, args=(todo["id"],),
                )
            with col_text:
                color = CATEGORY_COLORS[todo["category"]]
                badge = (
                    f"<span style='background:{color};color:#fff;font-size:12px;"
                    f"padding:2px 8px;border-radius:999px;margin-left:6px;'>"
                    f"{CATEGORY_LABELS[todo['category']]}</span>"
                )
                safe_text = html.escape(todo["text"])  # XSS 방지
                if todo["completed"]:
                    text_html = f"<span style='text-decoration:line-through;color:#999;'>{safe_text}</span>"
                else:
                    text_html = f"<span>{safe_text}</span>"
                st.markdown(text_html + badge, unsafe_allow_html=True)
            with col_edit:
                st.button("수정", key=f"edit_{todo['id']}", use_container_width=True,
                          on_click=start_edit, args=(todo["id"],))
            with col_del:
                st.button("삭제", key=f"del_{todo['id']}", use_container_width=True,
                          on_click=delete_todo, args=(todo["id"],))

# --- 완료 항목 일괄 삭제 ---
if any(t["completed"] for t in todos):
    st.divider()
    st.button("완료 항목 삭제", on_click=clear_completed)
