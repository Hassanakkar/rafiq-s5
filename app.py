# ... existing code ...
        DEFAULT_MODULES.forEach(m => {
          if (!chosenSet.has(m.code)) streak[m.code] = 0;
        });

        daysList.push({ dayNum: d + 1, dateStr, items, totalH });
      }
      return daysList;
    }

    # ==============================================================================
    # الهيدر العلوي وشريط التنقل (لا يظهر محتوى أي قسم حتى يضغط المستخدم عليه)
    # ==============================================================================
    st.markdown(
        """
        <style>
          .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1120px;
          }
          .rafiq-header-box {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 20px;
            padding: 18px 20px 14px 20px;
            margin-bottom: 18px;
            box-shadow: 0 4px 20px -4px rgba(15, 23, 42, 0.05);
          }
          .rafiq-nav-wrap {
            margin-top: 10px;
            margin-bottom: 22px;
            padding: 8px 10px;
            background: #ffffff;
            border: 1px solid #e2e8f0;
            border-radius: 18px;
            box-shadow: 0 2px 10px -2px rgba(15, 23, 42, 0.04);
          }
          .rafiq-card {
            border: 1px solid #e2e8f0;
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 12px;
            background: #f8fafc;
          }
          .rafiq-vid-card {
            border: 1px solid #ddd6fe;
            border-radius: 16px;
            padding: 14px 16px;
            margin-bottom: 12px;
            background: #f5f3ff;
          }
          div.stButton > button {
            border-radius: 12px !important;
            font-weight: 700 !important;
            padding-top: 0.45rem !important;
            padding-bottom: 0.45rem !important;
          }
          div.stButton > button[kind="primary"] {
            background-color: #2563eb !important;
            border-color: #2563eb !important;
            color: #ffffff !important;
          }
        </style>
        """,
        unsafe_allow_html=True,
    )

    st.session_state.setdefault("active_sec", "none")
    st.session_state.setdefault("selected_cours_mod", "")
    st.session_state.setdefault("selected_res_mod", "")
    st.session_state.setdefault("selected_vid_mod", "Excel avancé")

    st.markdown("<div class='rafiq-header-box'>", unsafe_allow_html=True)
    if current_user().get("logged_in"):
        badge_txt = "👑 حساب الملك" if is_owner() else "👤 حساب الطالب"
        st.markdown(
            f"<div style='text-align:center;margin-bottom:6px;'><span style='background:#fef3c7;color:#92400e;padding:4px 12px;border-radius:12px;font-size:12px;font-weight:800;'>{badge_txt}</span></div>",
            unsafe_allow_html=True,
        )

    st.markdown(
        "<h1 style='text-align:center;margin:0 0 14px 0;font-size:1.75rem;font-weight:800;color:#0f172a;'>⚛️ Rafiq · S5 · Physique</h1>",
        unsafe_allow_html=True,
    )

    top_l, top_spacer, top_r = st.columns([1.45, 4.1, 1.45])
    with top_l:
        if st.button("🔐 " + ("حسابي" if current_user().get("logged_in") else "تسجيل الدخول"), key="btn_top_login", type="primary", use_container_width=True):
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
    st.markdown("</div>", unsafe_allow_html=True)

    # شريط الأقسام: كتلة واحدة (Planning -> Cours -> Résumés -> Réviser -> Vidéos -> Notes) وأمامها زر البحث
    st.markdown("<div class='rafiq-nav-wrap'>", unsafe_allow_html=True)
    nav_cols = st.columns([1.1, 1.1, 1.2, 1.2, 1.1, 1.1, 1.0])
    nav_specs = [
        ("📅 Planning", "Planning"),
        ("📖 Cours", "Cours"),
        ("📄 Résumés", "Résumés"),
        ("🃏 Réviser", "Réviser"),
        ("🎬 Vidéos", "Vidéos"),
        ("📝 Notes", "Notes"),
        ("🔍 بحث", "Recherche"),
    ]
    for idx, (lbl, sec_key) in enumerate(nav_specs):
        with nav_cols[idx]:
            is_sel = st.session_state["active_sec"] == sec_key
            if st.button(lbl, key=f"nav_{sec_key}", type="primary" if is_sel else "secondary", use_container_width=True):
                st.session_state["active_sec"] = sec_key
                if sec_key == "Cours":
                    st.session_state["selected_cours_mod"] = ""
                elif sec_key == "Résumés":
                    st.session_state["selected_res_mod"] = ""
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    active_sec = st.session_state["active_sec"]

    if active_sec == "none":
        st.caption("اختر قسماً من الأعلى لعرض محتواه.")

    elif active_sec == "Planning":
# ... existing code ...
        for m in modules:
            st.markdown(
                f"<div class='rafiq-card'><b>{m['name']}</b> · {fmt_hours(m['total_hours'])} · Rythme: {fmt_hours(m['rythme'])}/j</div>",
                unsafe_allow_html=True,
            )

    elif active_sec == "Résumés":
        st.subheader("📄 Résumés & Fiches")
        modules = load_modules()
        mod_names = [m["name"] for m in modules]
        chosen_rm = st.session_state.get("selected_res_mod", "")

        # خانات الموديلات أولاً
        st.markdown("**اختر الموديل:**")
        r_cols = st.columns(3)
        for idx, m_name in enumerate(mod_names):
            with r_cols[idx % 3]:
                is_pk = chosen_rm == m_name
                if st.button(f"📑 {m_name}", key=f"res_card_{idx}", type="primary" if is_pk else "secondary", use_container_width=True):
                    st.session_state["selected_res_mod"] = "" if is_pk else m_name
                    st.rerun()

        if chosen_rm:
            st.divider()
            st.markdown(f"### 📑 Résumés · {chosen_rm}")
            # إضافة الملخص في الأعلى ضمن خانة الموديل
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

            c_rlist = get_conn()
            try:
                res_rows = c_rlist.execute(
                    "SELECT * FROM resume_files WHERE module_name = ? AND status = 'approved' ORDER BY id DESC;",
                    (chosen_rm,),
                ).fetchall()
            finally:
                c_rlist.close()

            for rr in res_rows:
                st.markdown(
                    f"<div class='rafiq-card'><b>📑 {rr['title']}</b> <span style='opacity:0.7;'>({rr['file_name']})</span></div>",
                    unsafe_allow_html=True,
                )

    elif active_sec == "Vidéos":
        st.markdown("<h2 style='color:#4c1d95;'>🎬 Vidéos par matière</h2>", unsafe_allow_html=True)
        modules = load_modules()
        mod_names = [m["name"] for m in modules]
        chosen_vm = st.session_state.get("selected_vid_mod") or mod_names[0]

        # خانات الموديلات أولاً
        v_cols = st.columns(3)
        for idx, m_name in enumerate(mod_names):
            with v_cols[idx % 3]:
                is_pk = chosen_vm == m_name
                if st.button(f"🎬 {m_name}", key=f"vid_card_{idx}", type="primary" if is_pk else "secondary", use_container_width=True):
                    st.session_state["selected_vid_mod"] = m_name
                    st.rerun()

        st.divider()
        st.markdown(f"<h3 style='color:#5b21b6;'>🎬 Vidéos · {chosen_vm}</h3>", unsafe_allow_html=True)

        # إضافة الفيديو في الأعلى داخل خانة الموديل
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

        c_vlist = get_conn()
        try:
            vid_rows = c_vlist.execute(
                "SELECT * FROM module_videos WHERE module_name = ? AND status = 'approved' ORDER BY id DESC;",
                (chosen_vm,),
            ).fetchall()
            vu_rows = c_vlist.execute(
                "SELECT video_id, is_vu FROM video_views WHERE account_key = ?;",
                (account_key(),),
            ).fetchall()
        finally:
            c_vlist.close()

        vu_map = {int(r["video_id"]): bool(r["is_vu"]) for r in vu_rows}
        for vr in vid_rows:
            vid_id = int(vr["id"])
            is_seen = vu_map.get(vid_id, False)
            st.markdown(
                f"<div class='rafiq-vid-card'><b>▶ {vr['title']}</b><br/><a href='{vr['url']}' target='_blank'>{vr['url']}</a></div>",
                unsafe_allow_html=True,
            )
            if st.button("Vu ✓" if is_seen else "Non vu", key=f"vu_btn_{vid_id}"):
                c_vu = get_conn()
                try:
                    c_vu.execute(
                        """
                        INSERT INTO video_views (account_key, video_id, is_vu, updated_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(account_key, video_id) DO UPDATE SET
                            is_vu = excluded.is_vu,
                            updated_at = excluded.updated_at;
                        """,
                        (account_key(), vid_id, 0 if is_seen else 1, now_str()),
                    )
                    c_vu.commit()
                finally:
                    c_vu.close()
                st.rerun()

    elif active_sec == "Notes":
# ... existing code ...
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
