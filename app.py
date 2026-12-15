import base64
from datetime import datetime, timedelta
import hashlib
import math
import os
import sqlite3
import streamlit as st

# ==============================================================================
# إعدادات التطبيق الأساسية وهوية المالك (S5 = Semestre 5)
# ==============================================================================
st.set_page_config(
    page_title="Rafiq · S5",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)

OWNER_EMAIL = os.environ.get("RAFIQ_OWNER_EMAIL", "hassanarhassanar4@gmail.com").strip().lower()
DB_PATH = os.environ.get("RAFIQ_DB_PATH", "rafiq_s5.db")
UPLOAD_DIR = os.environ.get("RAFIQ_UPLOAD_DIR", "rafiq_uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

DEFAULT_MODULES = [
    {"code": "ELEC_ANA", "name": "Électronique analogique", "short": "Élec. Analog.", "hours": 20.0, "days": 22, "rythme": 2.0, "difficult": True},
    {"code": "EXCL_AV", "name": "Excel avancé", "short": "Excel avancé", "hours": 10.0, "days": 15, "rythme": 1.0, "difficult": False},
    {"code": "MECA_VIB", "name": "Mécanique analytique et vibrations", "short": "Méca. Analyt.", "hours": 21.0, "days": 23, "rythme": 2.0, "difficult": True},
    {"code": "PHYS_STAT", "name": "Physique statistique", "short": "Phys. Stat.", "hours": 24.0, "days": 25, "rythme": 2.5, "difficult": True},
    {"code": "PHYS_NUCL", "name": "Physique nucléaire", "short": "Phys. Nucléaire", "hours": 17.0, "days": 21, "rythme": 1.5, "difficult": True},
    {"code": "PHYS_MAT", "name": "Physique des matériaux", "short": "Phys. Matériaux", "hours": 15.0, "days": 18, "rythme": 1.5, "difficult": False},
    {"code": "ANG", "name": "Anglais", "short": "Anglais", "hours": 12.0, "days": 16, "rythme": 1.0, "difficult": False},
]


# ==============================================================================
# دوال مساعدة لقاعدة البيانات والمصادقة
# ==============================================================================
def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def today_key() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def hash_password(raw_pw: str) -> str:
    return hashlib.sha256(("rafiq_s5_salt::" + raw_pw).encode("utf-8")).hexdigest()


def round_half(val: float) -> float:
    return round(val * 2.0) / 2.0


def fmt_hours(val: float) -> str:
    r = round_half(val)
    return f"{int(r)} h" if r == int(r) else f"{r:.1f} h"


def init_db() -> None:
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS study_modules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL UNIQUE,
                short_name TEXT NOT NULL,
                total_hours REAL NOT NULL DEFAULT 15.0,
                target_days INTEGER NOT NULL DEFAULT 20,
                rythme REAL NOT NULL DEFAULT 1.5,
                is_difficult INTEGER NOT NULL DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS account_planning_state (
                account_key TEXT PRIMARY KEY,
                last_plan_date TEXT NOT NULL,
                carried_hours_json TEXT NOT NULL DEFAULT '{}',
                rattrapage_codes_json TEXT NOT NULL DEFAULT '[]',
                completed_today_json TEXT NOT NULL DEFAULT '[]'
            );

            CREATE TABLE IF NOT EXISTS cours_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_name TEXT NOT NULL,
                category TEXT NOT NULL, -- cours | tds | examens
                file_name TEXT NOT NULL,
                file_kind TEXT NOT NULL DEFAULT 'pdf', -- pdf | image
                file_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'approved', -- approved | pending
                submitted_by TEXT NOT NULL DEFAULT 'owner',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS resume_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_name TEXT NOT NULL,
                title TEXT NOT NULL,
                file_name TEXT NOT NULL,
                file_kind TEXT NOT NULL DEFAULT 'pdf', -- pdf | image
                file_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'approved', -- approved | pending
                submitted_by TEXT NOT NULL DEFAULT 'owner',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS module_videos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_name TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'approved', -- approved | pending
                submitted_by TEXT NOT NULL DEFAULT 'owner',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS video_views (
                account_key TEXT NOT NULL,
                video_id INTEGER NOT NULL,
                is_vu INTEGER NOT NULL DEFAULT 1,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (account_key, video_id)
            );

            CREATE TABLE IF NOT EXISTS notes_announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                body TEXT NOT NULL DEFAULT '',
                file_name TEXT NOT NULL DEFAULT '',
                file_kind TEXT NOT NULL DEFAULT '',
                file_path TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'approved', -- approved | pending
                submitted_by TEXT NOT NULL DEFAULT 'owner',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notification_reads (
                account_key TEXT NOT NULL,
                note_id INTEGER NOT NULL,
                read_at TEXT NOT NULL,
                PRIMARY KEY (account_key, note_id)
            );

            CREATE TABLE IF NOT EXISTS revision_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                module_name TEXT NOT NULL,
                question_text TEXT NOT NULL,
                answer_text TEXT NOT NULL,
                front_image_b64 TEXT NOT NULL DEFAULT '',
                back_image_b64 TEXT NOT NULL DEFAULT '',
                owner_account_key TEXT NOT NULL DEFAULT 'owner',
                is_public INTEGER NOT NULL DEFAULT 1,
                status TEXT NOT NULL DEFAULT 'approved', -- approved | pending
                submitted_by TEXT NOT NULL DEFAULT 'owner',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS srs_progress (
                account_key TEXT NOT NULL,
                card_id INTEGER NOT NULL,
                rating_key TEXT NOT NULL,
                rating_label TEXT NOT NULL,
                interval_days INTEGER NOT NULL DEFAULT 1,
                review_count INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (account_key, card_id)
            );
            """
        )

        # تعبئة الموديلات الافتراضية ومزامنتها مع القائمة المعتمدة (7 موديلات فقط)
        allowed_names = [m["name"] for m in DEFAULT_MODULES]
        placeholders = ",".join(["?"] * len(allowed_names))
        cur.execute(f"DELETE FROM study_modules WHERE name NOT IN ({placeholders});", allowed_names)
        for m in DEFAULT_MODULES:
            cur.execute(
                """
                INSERT INTO study_modules (code, name, short_name, total_hours, target_days, rythme, is_difficult)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET
                    code = excluded.code,
                    short_name = excluded.short_name,
                    total_hours = excluded.total_hours,
                    target_days = excluded.target_days,
                    rythme = excluded.rythme,
                    is_difficult = excluded.is_difficult;
                """,
                (m["code"], m["name"], m["short"], m["hours"], m["days"], m["rythme"], 1 if m["difficult"] else 0),
            )

        # ترقية جدول بطاقات المراجعة بأعمدة الحساب الأصلي وحالة النشر العام والموافقة
        rc_cols = {r["name"] for r in cur.execute("PRAGMA table_info(revision_cards);").fetchall()}
        if "owner_account_key" not in rc_cols:
            cur.execute("ALTER TABLE revision_cards ADD COLUMN owner_account_key TEXT NOT NULL DEFAULT 'owner';")
        if "is_public" not in rc_cols:
            cur.execute("ALTER TABLE revision_cards ADD COLUMN is_public INTEGER NOT NULL DEFAULT 1;")
        if "status" not in rc_cols:
            cur.execute("ALTER TABLE revision_cards ADD COLUMN status TEXT NOT NULL DEFAULT 'approved';")
        if "submitted_by" not in rc_cols:
            cur.execute("ALTER TABLE revision_cards ADD COLUMN submitted_by TEXT NOT NULL DEFAULT 'owner';")

        # مسح جميع الملفات الموجودة في قاعدة البيانات ومجلد الرفع باستثناء مواعيد الامتحانات (examens)
        if os.environ.get("RAFIQ_KEEP_EXISTING_FILES", "0") != "1":
            kept_paths = {
                r["file_path"]
                for r in cur.execute("SELECT file_path FROM cours_files WHERE category = 'examens' AND file_path != '';").fetchall()
            }
            cur.execute("DELETE FROM cours_files WHERE category != 'examens';")
            cur.execute("DELETE FROM resume_files;")
            cur.execute("UPDATE notes_announcements SET file_name = '', file_kind = '', file_path = '';")

            if os.path.isdir(UPLOAD_DIR):
                for fname in os.listdir(UPLOAD_DIR):
                    fpath = os.path.join(UPLOAD_DIR, fname)
                    if os.path.isfile(fpath) and fpath not in kept_paths:
                        try:
                            os.remove(fpath)
                        except OSError:
                            pass

        conn.commit()
    finally:
        conn.close()


init_db()


def current_user() -> dict:
    st.session_state.setdefault("user", {"logged_in": False, "full_name": "Visiteur S5", "email": ""})
    return st.session_state["user"]


def is_owner() -> bool:
    u = current_user()
    return bool(u.get("logged_in") and (u.get("email") or "").strip().lower() == OWNER_EMAIL)


def account_key() -> str:
    u = current_user()
    if u.get("logged_in") and u.get("email"):
        return u["email"].strip().lower()
    return "guest"


def submitter_label() -> str:
    u = current_user()
    return u["email"] if u.get("logged_in") and u.get("email") else "Visiteur S5"


def load_modules() -> list[dict]:
    conn = get_conn()
    try:
        rows = conn.execute("SELECT * FROM study_modules ORDER BY id ASC;").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def compute_pace_metrics(modules: list[dict]) -> dict:
    sum_rythme = round_half(sum(float(m.get("rythme", 1.5)) for m in modules))
    total_hours = round_half(sum(float(m.get("total_hours", 15.0)) for m in modules))
    horizon = max([int(m.get("target_days", 20)) for m in modules] or [20])
    avg = total_hours / max(1, horizon)
    min_daily = max(1.0, round_half(avg))
    max_daily = max(min_daily + 0.5, round_half(max(avg * 1.25, sum_rythme * 0.6)))
    return {
        "sum_rythme": sum_rythme,
        "total_hours": total_hours,
        "horizon": horizon,
        "min_daily": min_daily,
        "max_daily": max_daily,
    }


def build_daily_schedule(modules: list[dict]) -> list[dict]:
    pace = compute_pace_metrics(modules)
    budget = round_half((pace["min_daily"] + pace["max_daily"]) / 2.0)
    rem = {m["code"]: round_half(float(m.get("total_hours", 15.0))) for m in modules}
    days_out = []
    base_dt = datetime.now()
    for d in range(pace["horizon"]):
        dt = base_dt + timedelta(days=d)
        date_str = dt.strftime("%d/%m")
        candidates = []
        for m in modules:
            code = m["code"]
            r = rem.get(code, 0.0)
            if r <= 0:
                continue
            days_left = max(1, int(m.get("target_days", 20)) - d)
            urgency = r / days_left
            candidates.append((urgency, m))
        candidates.sort(key=lambda x: x[0], reverse=True)
        chosen = [x[1] for x in candidates[:4]]
        items = []
        tot_h = 0.0
        for m in chosen:
            code = m["code"]
            alloc = min(rem[code], max(0.5, round_half(budget / max(1, len(chosen)))))
            if alloc <= 0:
                continue
            rem[code] = round_half(rem[code] - alloc)
            tot_h = round_half(tot_h + alloc)
            items.append({"code": code, "name": m["name"], "short": m["short_name"], "hours": alloc})
        days_out.append({"day_num": d + 1, "date_str": date_str, "items": items, "total_h": tot_h})
    return days_out


# ==============================================================================
# الهيدر العلوي وشريط التنقل (لا يظهر محتوى أي قسم حتى يضغط المستخدم عليه)
# ==============================================================================
st.markdown(
    """
    <style>
      .rafiq-card {
        border: 1px solid rgba(148, 163, 184, 0.28);
        border-radius: 16px;
        padding: 14px 16px;
        margin-bottom: 10px;
        background: rgba(248, 250, 252, 0.75);
      }
    </style>
    """,
    unsafe_allow_html=True,
)

st.session_state.setdefault("active_sec", "none")
st.session_state.setdefault("selected_cours_mod", "")

if current_user().get("logged_in"):
    badge_txt = "👑 حساب الملك" if is_owner() else "👤 حساب الطالب"
    st.caption(badge_txt)

st.markdown("<h1 style='text-align:center;'>📚 Rafiq · S5 · Physique</h1>", unsafe_allow_html=True)

top_l, top_spacer, top_r = st.columns([1.4, 4.2, 1.4])
with top_l:
    if st.button("🔐 " + ("حسابي" if current_user().get("logged_in") else "تسجيل الدخول"), key="btn_top_login", use_container_width=True):
        st.session_state["active_sec"] = "Compte"
        st.rerun()
with top_r:
    c_n = get_conn()
    try:
        all_n = c_n.execute("SELECT id FROM notes_announcements WHERE status = 'approved';").fetchall()
        read_n = c_n.execute(
            "SELECT note_id FROM notification_reads WHERE account_key = ?;",
            (account_key(),),
        ).fetchall()
    finally:
        c_n.close()
    read_ids = {int(r["note_id"]) for r in read_n}
    unread_cnt = sum(1 for r in all_n if int(r["id"]) not in read_ids)
    notif_lbl = f"🔔 Notifications ({unread_cnt})" if unread_cnt > 0 else "🔔 Notifications"
    if st.button(notif_lbl, key="btn_top_notif", use_container_width=True):
        st.session_state["active_sec"] = "Notifications"
        st.rerun()

# شريط الأقسام من اليسار إلى اليمين: بحث -> Planning -> Cours -> Résumés -> Réviser -> Vidéos -> Notes
nav_cols = st.columns([1.0, 1.1, 1.1, 1.2, 1.2, 1.1, 1.1])
nav_specs = [
    ("🔍 بحث", "Recherche"),
    ("📅 Planning", "Planning"),
    ("📖 Cours", "Cours"),
    ("📄 Résumés", "Résumés"),
    ("🃏 Réviser", "Réviser"),
    ("🎬 Vidéos", "Vidéos"),
    ("📝 Notes", "Notes"),
]
for idx, (lbl, sec_key) in enumerate(nav_specs):
    with nav_cols[idx]:
        is_sel = st.session_state["active_sec"] == sec_key
        if st.button(lbl, key=f"nav_{sec_key}", type="primary" if is_sel else "secondary", use_container_width=True):
            st.session_state["active_sec"] = sec_key
            if sec_key == "Cours":
                st.session_state["selected_cours_mod"] = ""
            st.rerun()

active_sec = st.session_state["active_sec"]

if active_sec == "none":
    st.caption("اختر قسماً من الأعلى لعرض محتواه.")

elif active_sec == "Planning":
    st.subheader("📅 Planning")
    modules = load_modules()
    pace = compute_pace_metrics(modules)
    schedule = build_daily_schedule(modules)
    today_plan = schedule[0] if schedule else {"items": [], "total_h": 0.0}

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("مجموع الساعات", fmt_hours(pace["total_hours"]))
    m2.metric("Somme des rythmes", fmt_hours(pace["sum_rythme"]))
    m3.metric("الحد الأدنى اليومي", fmt_hours(pace["min_daily"]))
    m4.metric("الحد الأقصى اليومي", fmt_hours(pace["max_daily"]))

    with st.expander(f"✅ À faire aujourd'hui ({fmt_hours(today_plan['total_h'])})", expanded=False):
        st.session_state.setdefault("done_today_codes", [])
        done_set = set(st.session_state["done_today_codes"])
        for it in today_plan["items"]:
            checked = st.checkbox(
                f"{it['name']} — {fmt_hours(it['hours'])}",
                value=it["code"] in done_set,
                key=f"todo_chk_{it['code']}",
            )
            if checked:
                done_set.add(it["code"])
            else:
                done_set.discard(it["code"])
        st.session_state["done_today_codes"] = list(done_set)

    with st.expander("🗓️ Les 7 prochains jours", expanded=False):
        seven_cols = st.columns(7)
        for idx, d_item in enumerate(schedule[:7]):
            with seven_cols[idx]:
                st.markdown(f"**Jour {d_item['day_num']}** ({d_item['date_str']})")
                st.caption(f"المجموع: {fmt_hours(d_item['total_h'])}")
                for it in d_item["items"]:
                    st.markdown(f"- {it['short']}: **{fmt_hours(it['hours'])}**")

    for m in modules:
        st.markdown(
            f"<div class='rafiq-card'><b>{m['name']}</b> · {fmt_hours(m['total_hours'])} · Rythme: {fmt_hours(m['rythme'])}/j</div>",
            unsafe_allow_html=True,
        )

elif active_sec == "Cours":
    st.subheader("📖 Cours, TDs et examens")
    modules = load_modules()
    mod_names = [m["name"] for m in modules]
    chosen_m = st.session_state.get("selected_cours_mod", "")
    acc_k = account_key()

    # عرض الموديلات أولاً؛ وعند الضغط على موديل تظهر صفحته وتفاصيله (ملفات + Réviser + Résumés + Vidéos + الإضافة)
    st.markdown("**اختر الموديل:**")
    grid_cols = st.columns(3)
    for idx, m_name in enumerate(mod_names):
        with grid_cols[idx % 3]:
            is_picked = chosen_m == m_name
            if st.button(
                f"📘 {m_name}",
                key=f"cours_card_{idx}",
                type="primary" if is_picked else "secondary",
                use_container_width=True,
            ):
                st.session_state["selected_cours_mod"] = "" if is_picked else m_name
                st.rerun()

    if chosen_m:
        st.divider()
        st.markdown(f"### 📘 {chosen_m}")
        cat = st.radio("التصنيف", options=["cours", "tds", "examens"], horizontal=True, key="cours_cat_rad")
        up_f = st.file_uploader("رفع ملف (PDF أو صورة)", type=["pdf", "png", "jpg", "jpeg", "webp"], key="cours_up")
        if st.button("حفظ الملف", type="primary", key="cours_save_btn") and up_f is not None:
            safe_name = f"{int(datetime.now().timestamp())}_{up_f.name}"
            fpath = os.path.join(UPLOAD_DIR, safe_name)
            with open(fpath, "wb") as out:
                out.write(up_f.getvalue())
            fkind = "image" if (up_f.type or "").startswith("image/") else "pdf"
            status_val = "approved" if is_owner() else "pending"
            c_ins = get_conn()
            try:
                c_ins.execute(
                    """
                    INSERT INTO cours_files (module_name, category, file_name, file_kind, file_path, status, submitted_by, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (chosen_m, cat, up_f.name, fkind, fpath, status_val, submitter_label(), now_str()),
                )
                c_ins.commit()
            finally:
                c_ins.close()
            st.success("تم الحفظ." if is_owner() else "تم الإرسال للموافقة ولن يظهر للجميع حتى يقبله الملك.")
            st.rerun()

        c_show = get_conn()
        try:
            rows = c_show.execute(
                "SELECT * FROM cours_files WHERE module_name = ? AND category = ? AND status = 'approved' ORDER BY id DESC;",
                (chosen_m, cat),
            ).fetchall()
            m_cards = c_show.execute(
                """
                SELECT * FROM revision_cards
                WHERE module_name = ? AND (is_public = 1 OR owner_account_key = ?)
                ORDER BY id DESC;
                """,
                (chosen_m, acc_k),
            ).fetchall()
            m_res = c_show.execute(
                "SELECT * FROM resume_files WHERE module_name = ? AND status = 'approved' ORDER BY id DESC;",
                (chosen_m,),
            ).fetchall()
            m_vids = c_show.execute(
                "SELECT * FROM module_videos WHERE module_name = ? AND status = 'approved' ORDER BY id DESC;",
                (chosen_m,),
            ).fetchall()
        finally:
            c_show.close()

        for r in rows:
            st.markdown(f"- 📄 **{r['file_name']}**")

        st.divider()
        st.markdown(f"#### 🃏 بطاقات Réviser · {chosen_m}")
        for mc in m_cards:
            scope_txt = "للجميع" if int(mc["is_public"]) == 1 else "في حسابك فقط"
            with st.expander(f"❓ {mc['question_text']} ({scope_txt})", expanded=False):
                st.write(mc["answer_text"])
                if mc["front_image_b64"]:
                    st.image(base64.b64decode(mc["front_image_b64"]), width=260)
                if mc["back_image_b64"]:
                    st.image(base64.b64decode(mc["back_image_b64"]), width=260)

        with st.expander("➕ إضافة بطاقة Réviser لهذا الموديل (كتابة أو صورة)", expanded=False):
            with st.form(f"mod_add_rc_{chosen_m}", clear_on_submit=True):
                mq = st.text_input("السؤال")
                ma = st.text_area("الإجابة", height=70)
                mf_img = st.file_uploader("صورة السؤال (اختياري)", type=["png", "jpg", "jpeg", "webp"], key=f"m_fq_{chosen_m}")
                mb_img = st.file_uploader("صورة الإجابة (اختياري)", type=["png", "jpg", "jpeg", "webp"], key=f"m_bq_{chosen_m}")
                if st.form_submit_button("حفظ البطاقة", type="primary"):
                    f_b64 = base64.b64encode(mf_img.getvalue()).decode("utf-8") if mf_img else ""
                    b_b64 = base64.b64encode(mb_img.getvalue()).decode("utf-8") if mb_img else ""
                    q_final = mq.strip() or ("سؤال بالصورة" if f_b64 else "")
                    a_final = ma.strip() or ("إجابة بالصورة" if b_b64 else "")
                    if q_final and a_final:
                        own_f = is_owner()
                        c_mc = get_conn()
                        try:
                            c_mc.execute(
                                """
                                INSERT INTO revision_cards (
                                    module_name, question_text, answer_text,
                                    front_image_b64, back_image_b64,
                                    owner_account_key, is_public, status, submitted_by, created_at
                                )
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                                """,
                                (
                                    chosen_m, q_final, a_final, f_b64, b_b64,
                                    acc_k, 1 if own_f else 0, "approved" if own_f else "pending",
                                    submitter_label(), now_str(),
                                ),
                            )
                            c_mc.commit()
                        finally:
                            c_mc.close()
                        st.success("تمت الإضافة." if own_f else "أضيفت في حسابك وبانتظار قرار الملك للجميع.")
                        st.rerun()

        st.markdown(f"#### 📄 Résumés · {chosen_m}")
        for mr in m_res:
            st.markdown(f"- 📑 **{mr['title']}** ({mr['file_name']})")
        with st.expander("➕ إضافة Résumé لهذا الموديل", expanded=False):
            m_rt = st.text_input("عنوان الملخص", key=f"m_rt_{chosen_m}")
            m_rf = st.file_uploader("ملف الملخص", type=["pdf", "png", "jpg", "jpeg", "webp"], key=f"m_rf_{chosen_m}")
            if st.button("حفظ الملخص", key=f"m_rb_{chosen_m}") and m_rt.strip() and m_rf is not None:
                sname = f"res_{int(datetime.now().timestamp())}_{m_rf.name}"
                spath = os.path.join(UPLOAD_DIR, sname)
                with open(spath, "wb") as out:
                    out.write(m_rf.getvalue())
                skind = "image" if (m_rf.type or "").startswith("image/") else "pdf"
                sstat = "approved" if is_owner() else "pending"
                c_mr = get_conn()
                try:
                    c_mr.execute(
                        "INSERT INTO resume_files (module_name, title, file_name, file_kind, file_path, status, submitted_by, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?);",
                        (chosen_m, m_rt.strip(), m_rf.name, skind, spath, sstat, submitter_label(), now_str()),
                    )
                    c_mr.commit()
                finally:
                    c_mr.close()
                st.success("تم الحفظ." if is_owner() else "تم الإرسال للموافقة.")
                st.rerun()

        st.markdown(f"#### 🎬 Vidéos · {chosen_m}")
        for mv in m_vids:
            st.markdown(f"- ▶️ [{mv['title']}]({mv['url']})")
        with st.expander("➕ إضافة Vidéo لهذا الموديل", expanded=False):
            m_vt = st.text_input("عنوان الفيديو", key=f"m_vt_{chosen_m}")
            m_vu = st.text_input("رابط الفيديو", key=f"m_vu_{chosen_m}")
            if st.button("إضافة الفيديو", key=f"m_vb_{chosen_m}") and m_vt.strip() and m_vu.strip():
                vstat = "approved" if is_owner() else "pending"
                c_mv = get_conn()
                try:
                    c_mv.execute(
                        "INSERT INTO module_videos (module_name, title, url, status, submitted_by, created_at) VALUES (?, ?, ?, ?, ?, ?);",
                        (chosen_m, m_vt.strip(), m_vu.strip(), vstat, submitter_label(), now_str()),
                    )
                    c_mv.commit()
                finally:
                    c_mv.close()
                st.success("تمت الإضافة." if is_owner() else "تم الإرسال للموافقة.")
                st.rerun()

elif active_sec == "Résumés":
    st.subheader("📄 Résumés")
    modules = load_modules()
    mod_names = [m["name"] for m in modules]
    chosen_rm = st.selectbox("الموديل", options=mod_names, key="res_mod_sel")
    r_title = st.text_input("عنوان الملخص", key="res_title_inp")
    r_file = st.file_uploader("ملف الملخص (PDF أو صورة)", type=["pdf", "png", "jpg", "jpeg", "webp"], key="res_up")
    if st.button("حفظ الملخص", type="primary", key="res_save_btn") and r_title.strip() and r_file is not None:
        safe_name = f"res_{int(datetime.now().timestamp())}_{r_file.name}"
        fpath = os.path.join(UPLOAD_DIR, safe_name)
        with open(fpath, "wb") as out:
            out.write(r_file.getvalue())
        fkind = "image" if (r_file.type or "").startswith("image/") else "pdf"
        status_val = "approved" if is_owner() else "pending"
        c_r = get_conn()
        try:
            c_r.execute(
                """
                INSERT INTO resume_files (module_name, title, file_name, file_kind, file_path, status, submitted_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (chosen_rm, r_title.strip(), r_file.name, fkind, fpath, status_val, submitter_label(), now_str()),
            )
            c_r.commit()
        finally:
            c_r.close()
        st.success("تم الحفظ." if is_owner() else "تم الإرسال للموافقة.")
        st.rerun()

elif active_sec == "Vidéos":
    st.subheader("🎬 Vidéos")
    modules = load_modules()
    mod_names = [m["name"] for m in modules]
    chosen_vm = st.selectbox("الموديل", options=mod_names, key="vid_mod_sel")
    v_title = st.text_input("عنوان الفيديو", key="vid_title_inp")
    v_url = st.text_input("رابط الفيديو", key="vid_url_inp")
    if st.button("إضافة الفيديو", type="primary", key="vid_save_btn") and v_title.strip() and v_url.strip():
        status_val = "approved" if is_owner() else "pending"
        c_v = get_conn()
        try:
            c_v.execute(
                """
                INSERT INTO module_videos (module_name, title, url, status, submitted_by, created_at)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (chosen_vm, v_title.strip(), v_url.strip(), status_val, submitter_label(), now_str()),
            )
            c_v.commit()
        finally:
            c_v.close()
        st.success("تمت الإضافة." if is_owner() else "تم الإرسال للموافقة.")
        st.rerun()

elif active_sec == "Notes":
    st.subheader("📝 Notes & Annonces")
    # 1. نموذج الإضافة أولاً (كتابة + PDF + صور)
    n_title = st.text_input("عنوان الإعلان", key="note_title_inp")
    n_body = st.text_area("نص الإعلان", key="note_body_inp")
    n_file = st.file_uploader("إرفاق ملف (PDF أو صورة)", type=["pdf", "png", "jpg", "jpeg", "webp"], key="note_file_up")
    if st.button("نشر الإعلان", type="primary", key="note_save_btn") and n_title.strip():
        f_name, f_kind, f_path = "", "", ""
        if n_file is not None:
            f_name = n_file.name
            f_kind = "image" if (n_file.type or "").startswith("image/") else "pdf"
            safe_nf = f"note_{int(datetime.now().timestamp())}_{n_file.name}"
            f_path = os.path.join(UPLOAD_DIR, safe_nf)
            with open(f_path, "wb") as out:
                out.write(n_file.getvalue())
        status_val = "approved" if is_owner() else "pending"
        c_nt = get_conn()
        try:
            c_nt.execute(
                """
                INSERT INTO notes_announcements (title, category, body, file_name, file_kind, file_path, status, submitted_by, created_at)
                VALUES (?, 'Annonce Université', ?, ?, ?, ?, ?, ?, ?);
                """,
                (n_title.strip(), n_body.strip(), f_name, f_kind, f_path, status_val, submitter_label(), now_str()),
            )
            c_nt.commit()
        finally:
            c_nt.close()
        st.success("تم النشر." if is_owner() else "تم الإرسال للموافقة.")
        st.rerun()

    # 2. النوتس والإشعارات أسفل الإضافة
    st.divider()
    st.markdown("### 📌 النوتس والإشعارات المنشورة")
    c_nlist = get_conn()
    try:
        notes_rows = c_nlist.execute(
            "SELECT * FROM notes_announcements WHERE status = 'approved' ORDER BY id DESC;"
        ).fetchall()
    finally:
        c_nlist.close()

    if not notes_rows:
        st.caption("لا توجد إعلانات أو نوتس منشورة بعد.")
    for nr in notes_rows:
        st.markdown(
            f"<div class='rafiq-card'><b>🆕 {nr['title']}</b> <span style='opacity:0.7;'>({nr['created_at']})</span><br/>{nr['body'] or ''}</div>",
            unsafe_allow_html=True,
        )
        if nr["file_path"] and os.path.isfile(nr["file_path"]):
            if nr["file_kind"] == "image":
                st.image(nr["file_path"], width=320)
            else:
                with open(nr["file_path"], "rb") as pdf_f:
                    st.download_button(f"📥 تحميل {nr['file_name']}", data=pdf_f.read(), file_name=nr["file_name"], key=f"dl_note_{nr['id']}")

elif active_sec == "Notifications":
    st.subheader("🔔 Notifications")
    c_nf = get_conn()
    try:
        n_rows = c_nf.execute("SELECT * FROM notes_announcements WHERE status = 'approved' ORDER BY id DESC;").fetchall()
    finally:
        c_nf.close()
    for nr in n_rows:
        st.markdown(f"- **🆕 {nr['title']}** ({nr['created_at']}): {nr['body']}")

# ==============================================================================
# 7. قسم Réviser (بطاقات المراجعة: تظهر فوراً في حساب المنشئ + مقترحة للجميع حتى يقبلها الملك)
# ==============================================================================
elif active_sec == "Réviser":
    st.subheader("🃏 Réviser — سؤالاً بسؤال (Spaced Repetition)")
    modules = load_modules()
    mod_names = [m["name"] for m in modules]
    acc_k = account_key()

    # اقتراحات بطاقات الطلاب للجميع (تظهر للملك ليقبل نشرها للجميع أو يرفضها)
    c_pend = get_conn()
    try:
        pending_cards = c_pend.execute(
            "SELECT * FROM revision_cards WHERE status = 'pending' ORDER BY id DESC;"
        ).fetchall()
    finally:
        c_pend.close()

    if pending_cards:
        if is_owner():
            with st.container(border=True):
                st.markdown(f"### ⏳ بطاقات مقترحة للنشر للجميع ({len(pending_cards)})")
                st.caption("هذه البطاقات ظاهرة في حساب أصحابها، وتنتظر قرارك ليتم نشرها للجميع.")
                for pr in pending_cards:
                    p_item = dict(pr)
                    pc1, pc2, pc3 = st.columns([3.2, 0.9, 0.9])
                    with pc1:
                        st.markdown(f"**{p_item['module_name']}** · ❓ {p_item['question_text']}")
                        st.caption(f"الإجابة: {p_item['answer_text']} · بواسطة {p_item['submitted_by']}")
                        if p_item.get("front_image_b64"):
                            st.image(base64.b64decode(p_item["front_image_b64"]), width=180)
                    with pc2:
                        if st.button("نشر للجميع ✓", key=f"pub_rc_{p_item['id']}", type="primary"):
                            c_ap = get_conn()
                            try:
                                c_ap.execute(
                                    "UPDATE revision_cards SET is_public = 1, status = 'approved' WHERE id = ?;",
                                    (p_item["id"],),
                                )
                                c_ap.commit()
                            finally:
                                c_ap.close()
                            st.success("تم نشر البطاقة للجميع.")
                            st.rerun()
                    with pc3:
                        if st.button("عدم النشر ✕", key=f"rej_rc_{p_item['id']}"):
                            c_rj = get_conn()
                            try:
                                # تبقى في حساب صاحبها الأصلي ولا تُنشر للجميع
                                c_rj.execute(
                                    "UPDATE revision_cards SET is_public = 0, status = 'rejected_public' WHERE id = ?;",
                                    (p_item["id"],),
                                )
                                c_rj.commit()
                            finally:
                                c_rj.close()
                            st.warning("لم يتم نشرها للجميع (تبقى فقط في حساب صاحبها).")
                            st.rerun()
        else:
            my_pending = [dict(r) for r in pending_cards if r["owner_account_key"] == acc_k]
            if my_pending:
                st.info(f"⏳ لديك **{len(my_pending)}** بطاقة ظاهرة في حسابك وبانتظار موافقة الملك لتظهر للجميع.")

    # نموذج إضافة بطاقة لأي مستخدم (كتابة أو صورة)
    form_title = "➕ إضافة بطاقة مراجعة جديدة (كتابة أو صورة)"
    with st.expander(form_title, expanded=False):
        with st.form("add_rev_card_form", clear_on_submit=True):
            rc_mod = st.selectbox("الموديل", options=mod_names)
            rc_q = st.text_input("السؤال (كتابة)")
            rc_a = st.text_area("الإجابة (كتابة)", height=80)
            rc_f_img = st.file_uploader("صورة السؤال (اختياري)", type=["png", "jpg", "jpeg", "webp"])
            rc_b_img = st.file_uploader("صورة الإجابة (اختياري)", type=["png", "jpg", "jpeg", "webp"])
            if st.form_submit_button("حفظ البطاقة", type="primary"):
                f_b64 = base64.b64encode(rc_f_img.getvalue()).decode("utf-8") if rc_f_img else ""
                b_b64 = base64.b64encode(rc_b_img.getvalue()).decode("utf-8") if rc_b_img else ""
                q_txt = rc_q.strip() or ("سؤال بالصورة" if f_b64 else "")
                a_txt = rc_a.strip() or ("إجابة بالصورة" if b_b64 else "")
                if q_txt and a_txt:
                    owner_flag = is_owner()
                    c_rc = get_conn()
                    try:
                        c_rc.execute(
                            """
                            INSERT INTO revision_cards (
                                module_name, question_text, answer_text,
                                front_image_b64, back_image_b64,
                                owner_account_key, is_public, status, submitted_by, created_at
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                            """,
                            (
                                rc_mod,
                                q_txt,
                                a_txt,
                                f_b64,
                                b_b64,
                                acc_k,
                                1 if owner_flag else 0,
                                "approved" if owner_flag else "pending",
                                submitter_label(),
                                now_str(),
                            ),
                        )
                        c_rc.commit()
                    finally:
                        c_rc.close()
                    if owner_flag:
                        st.success("تمت إضافة البطاقة ونشرها للجميع.")
                    else:
                        st.success("تمت إضافة البطاقة في حسابك فوراً؛ وستُعرض للجميع بعد موافقة الملك.")
                    st.rerun()

    chosen_rev_mod = st.selectbox("Choisissez le module", options=[""] + mod_names, format_func=lambda x: "-- Choisissez le module --" if x == "" else x)
    if not chosen_rev_mod:
        st.info("اختر الموديل أعلاه لبدء المراجعة سؤالاً بسؤال.")
    else:
        c_rv = get_conn()
        try:
            cards = c_rv.execute(
                """
                SELECT * FROM revision_cards
                WHERE module_name = ?
                  AND (is_public = 1 OR owner_account_key = ?)
                ORDER BY id ASC;
                """,
                (chosen_rev_mod, acc_k),
            ).fetchall()
            srs_r = c_rv.execute("SELECT * FROM srs_progress WHERE account_key = ?;", (acc_k,)).fetchall()
        finally:
            c_rv.close()

        srs_map = {int(r["card_id"]): dict(r) for r in srs_r}
        card_list = [dict(c) for c in cards]
        card_list.sort(key=lambda item: (int(srs_map.get(int(item["id"]), {}).get("interval_days", 0)), int(item["id"])))

        if not card_list:
            st.warning("لا توجد بطاقات متاحة لهذا الموديل بعد.")
        else:
            idx_k = f"rev_idx_{acc_k}_{chosen_rev_mod}"
            ans_k = f"rev_ans_{acc_k}_{chosen_rev_mod}"
            st.session_state.setdefault(idx_k, 0)
            st.session_state.setdefault(ans_k, False)

            cur_i = int(st.session_state[idx_k]) % len(card_list)
            card = card_list[cur_i]
            cid = int(card["id"])

            st.markdown(f"**السؤال {cur_i + 1} من {len(card_list)}**")
            with st.container(border=True):
                scope_badge = "🌐 للجميع" if int(card.get("is_public", 1)) == 1 else "🔒 في حسابك فقط (بانتظار الملك)"
                st.caption(scope_badge)
                st.markdown(f"### ❓ {card['question_text']}")
                if card["front_image_b64"]:
                    st.image(base64.b64decode(card["front_image_b64"]), use_container_width=True)

                if st.button("👁️ أريني الإجابة", key=f"rev_show_{cid}"):
                    st.session_state[ans_k] = not bool(st.session_state[ans_k])
                    st.rerun()

                if st.session_state[ans_k]:
                    st.markdown(f"**الإجابة:** {card['answer_text']}")
                    if card["back_image_b64"]:
                        st.image(base64.b64decode(card["back_image_b64"]), use_container_width=True)

                ratings = [("forgot", "لم أتذكرها أبداً", 1), ("hard", "تذكرتها قليلاً", 2), ("good", "تذكرتها", 4), ("easy", "تذكرتها جيداً", 7)]
                r_cols = st.columns(4)
                for r_i, (rk, rl, rdays) in enumerate(ratings):
                    with r_cols[r_i]:
                        if st.button(rl, key=f"rate_{cid}_{rk}", use_container_width=True):
                            c_sp = get_conn()
                            try:
                                c_sp.execute(
                                    """
                                    INSERT INTO srs_progress (account_key, card_id, rating_key, rating_label, interval_days, review_count, updated_at)
                                    VALUES (?, ?, ?, ?, ?, 1, ?)
                                    ON CONFLICT(account_key, card_id) DO UPDATE SET
                                        rating_key = excluded.rating_key,
                                        rating_label = excluded.rating_label,
                                        interval_days = excluded.interval_days,
                                        review_count = srs_progress.review_count + 1,
                                        updated_at = excluded.updated_at;
                                    """,
                                    (acc_k, cid, rk, rl, rdays, now_str()),
                                )
                                c_sp.commit()
                            finally:
                                c_sp.close()
                            st.session_state[ans_k] = False
                            st.session_state[idx_k] = (cur_i + 1) % len(card_list)
                            st.rerun()

                if is_owner() or card.get("owner_account_key") == acc_k:
                    if st.button("🗑 حذف البطاقة", key=f"del_rc_{cid}"):
                        c_dc = get_conn()
                        try:
                            c_dc.execute("DELETE FROM revision_cards WHERE id = ?;", (cid,))
                            c_dc.execute("DELETE FROM srs_progress WHERE card_id = ?;", (cid,))
                            c_dc.commit()
                        finally:
                            c_dc.close()
                        st.session_state[ans_k] = False
                        st.rerun()


# ==============================================================================
# 8. قسم البحث الشامل (Recherche)
# ==============================================================================
elif active_sec == "Recherche":
    st.subheader("🔍 بحث شامل في المحتوى المنشور")
    q = st.text_input("ابحث عن درس، ملخص، فيديو، أو إعلان...").strip().lower()
    if q:
        c_s = get_conn()
        try:
            cf = c_s.execute("SELECT module_name, category, file_name FROM cours_files WHERE status = 'approved';").fetchall()
            rf = c_s.execute("SELECT module_name, title, file_name FROM resume_files WHERE status = 'approved';").fetchall()
            vd = c_s.execute("SELECT module_name, title, url FROM module_videos WHERE status = 'approved';").fetchall()
            nt = c_s.execute("SELECT category, title, body FROM notes_announcements WHERE status = 'approved';").fetchall()
        finally:
            c_s.close()

        hits = 0
        for r in cf:
            if q in r["file_name"].lower() or q in r["module_name"].lower():
                st.markdown(f"- 📖 **Cours ({r['module_name']} · {r['category']})**: {r['file_name']}")
                hits += 1
        for r in rf:
            if q in r["title"].lower() or q in r["file_name"].lower() or q in r["module_name"].lower():
                st.markdown(f"- 📄 **Résumé ({r['module_name']})**: {r['title']} ({r['file_name']})")
                hits += 1
        for r in vd:
            if q in r["title"].lower() or q in r["module_name"].lower():
                st.markdown(f"- 🎬 **Vidéo ({r['module_name']})**: [{r['title']}]({r['url']})")
                hits += 1
        for r in nt:
            if q in r["title"].lower() or q in r["body"].lower():
                st.markdown(f"- 📝 **Note [{r['category']}]**: {r['title']}")
                hits += 1
        if hits == 0:
            st.warning("لم يتم العثور على نتائج مطابقة.")


# ==============================================================================
# 9. قسم الحساب وتسجيل الدخول (أولاً البريد الإلكتروني، ثانياً كلمة السر)
# ==============================================================================
elif active_sec == "Compte":
    st.subheader("🔐 الحساب وتسجيل الدخول")
    if current_user()["logged_in"]:
        st.success(f"أنت مسجل الدخول باسم **{current_user()['full_name']}** (`{current_user()['email']}`)")
        if is_owner():
            st.info("👑 لديك صلاحيات المالك الكاملة لقبول أو رفض الإضافات المقترحة وإدارة الملفات.")
        else:
            st.info("👤 يمكنك اقتراح ملفات، ملخصات، فيديوهات، وإعلانات؛ وتُعرض للجميع فور موافقة المالك عليها.")
        if st.button("تسجيل الخروج"):
            st.session_state["user"] = {"logged_in": False, "full_name": "Visiteur S5", "email": ""}
            st.rerun()
    else:
        tab_login, tab_reg = st.tabs(["تسجيل الدخول", "إنشاء حساب جديد"])
        with tab_login:
            with st.form("login_form"):
                # أولاً البريد الإلكتروني، ثانياً كلمة السر
                login_email = st.text_input("البريد الإلكتروني (Email)").strip().lower()
                login_pw = st.text_input("كلمة السر (Mot de passe)", type="password")
                if st.form_submit_button("دخول", type="primary"):
                    if not login_email or not login_pw:
                        st.error("يرجى إدخال البريد الإلكتروني وكلمة السر.")
                    else:
                        c_u = get_conn()
                        try:
                            u_row = c_u.execute("SELECT * FROM users WHERE email = ?;", (login_email,)).fetchone()
                        finally:
                            c_u.close()
                        if u_row and u_row["password_hash"] == hash_password(login_pw):
                            st.session_state["user"] = {
                                "logged_in": True,
                                "full_name": u_row["full_name"],
                                "email": u_row["email"],
                            }
                            st.rerun()
                        else:
                            st.error("البريد الإلكتروني أو كلمة السر غير صحيحة.")

        with tab_reg:
            with st.form("register_form"):
                reg_email = st.text_input("البريد الإلكتروني (Email)").strip().lower()
                reg_pw = st.text_input("كلمة السر (Mot de passe)", type="password")
                reg_name = st.text_input("الاسم الكامل (اختياري)")
                if st.form_submit_button("إنشاء الحساب", type="primary"):
                    if not reg_email or not reg_pw:
                        st.error("البريد الإلكتروني وكلمة السر مطلوبان.")
                    else:
                        display_name = reg_name.strip() or reg_email.split("@")[0]
                        c_r = get_conn()
                        try:
                            exists = c_r.execute("SELECT id FROM users WHERE email = ?;", (reg_email,)).fetchone()
                            if exists:
                                st.error("هذا البريد الإلكتروني مسجل مسبقاً.")
                            else:
                                c_r.execute(
                                    "INSERT INTO users (full_name, email, password_hash, created_at) VALUES (?, ?, ?, ?);",
                                    (display_name, reg_email, hash_password(reg_pw), now_str()),
                                )
                                c_r.commit()
                                st.session_state["user"] = {
                                    "logged_in": True,
                                    "full_name": display_name,
                                    "email": reg_email,
                                }
                                st.rerun()
                        finally:
                            c_r.close()
