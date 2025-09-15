import streamlit as st
import pandas as pd
import json
from datetime import datetime
import altair as alt
import os

# === Simple Job Tracker for Streamlit Cloud ===
# Single-file app. Stores data in jobs_db.json in app directory.
# Features:
# - Add / edit / delete job cards
# - Fields with suggestions pulled from existing DB (selectbox + "Other")
# - Areas dropdown with ability to add new area
# - Interactive statistics page with filters and charts
# - Import / Export JSON / CSV

DB_PATH = "jobs_db.json"
DEFAULT_AREAS = ["строительство", "дизайн", "прочие"]
STATUS_OPTIONS = ["жду ответа", "в процессе", "закрыто"]

st.set_page_config(page_title="Job tracker", layout="wide")

@st.cache_resource
def ensure_db():
    # If DB doesn't exist, create with empty list and default meta
    if not os.path.exists(DB_PATH):
        init = {"areas": DEFAULT_AREAS.copy(), "jobs": []}
        with open(DB_PATH, "w", encoding="utf-8") as f:
            json.dump(init, f, ensure_ascii=False, indent=2)
    with open(DB_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_db(db):
    with open(DB_PATH, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    # Clear cache so ensure_db reloads updated file next run
    ensure_db.clear()

# Helpers for suggestion-enabled input: show selectbox with existing options + "-- Добавить другое --"
def suggestion_input(label, existing_vals, key, placeholder=""):
    opts = [""] + sorted(list(dict.fromkeys(existing_vals)))
    chosen = st.selectbox(label + " (выберите из базы или оставьте пустым чтобы ввести новое)", opts, key=key+"_sel")
    if chosen:
        return chosen
    else:
        return st.text_input(label + " — новый/ручной ввод", placeholder=placeholder, key=key+"_txt")

# Load DB
db = ensure_db()
jobs = pd.DataFrame(db.get("jobs", []))

# Sidebar navigation
st.sidebar.title("Job tracker — навигация")
page = st.sidebar.radio("Страница", ["Добавить заявку", "Список заявок", "Статистика", "Импорт/Экспорт", "Настройки"])

# SETTINGS: manage areas
if page == "Настройки":
    st.header("Настройки")
    st.subheader("Список областей")
    areas = db.get("areas", DEFAULT_AREAS)
    for i, a in enumerate(areas):
        st.write(f"{i+1}. {a}")
    new_area = st.text_input("Добавить новую область")
    if st.button("Добавить область") and new_area.strip():
        areas.append(new_area.strip())
        db["areas"] = areas
        save_db(db)
        st.success(f"Добавлена область: {new_area}")

# PAGE: Add job
elif page == "Добавить заявку":
    st.header("Создать новую карточку вакансии")
    with st.form("add_job_form"):
        # Areas with ability to add
        areas = db.get("areas", DEFAULT_AREAS)
        area_choice = st.selectbox("Область", areas + ["Добавить новую..."])
        if area_choice == "Добавить новую...":
            area = st.text_input("Впишите новую область")
            if area and area not in areas:
                areas.append(area)
                db["areas"] = areas
        else:
            area = area_choice

        # Suggestion-enabled inputs using existing DB values
        sources = jobs["source"].dropna().unique().tolist() if not jobs.empty else []
        source = suggestion_input("Источник", sources, key="source", placeholder="например LinkedIn")

        orgs = jobs["organization"].dropna().unique().tolist() if not jobs.empty else []
        organization = suggestion_input("Организация", orgs, key="organization", placeholder="например ООО Ромашка")

        positions = jobs["position"].dropna().unique().tolist() if not jobs.empty else []
        position = suggestion_input("Должность", positions, key="position", placeholder="например Инженер")

        vacancy_link = st.text_input("Ссылка на вакансию (URL)")
        date_applied = st.date_input("Дата подачи заявки", value=datetime.today())
        how_submitted_opts = jobs["how_submitted"].dropna().unique().tolist() if not jobs.empty else []
        how_submitted = suggestion_input("Как подана", how_submitted_opts, key="how_submitted", placeholder="например Email / LinkedIn")

        status = st.selectbox("Статус", STATUS_OPTIONS)
        date_response = st.date_input("Дата ответа (если есть)", value=None)
        # Note: streamlit's date_input requires default value; we'll accept None by using checkbox
        if st.checkbox("Есть дата ответа"): 
            date_response = st.date_input("Дата ответа")
        else:
            date_response = ""

        answer_text = st.text_area("Ответ (текст) — если есть")
        refusal_reason = st.text_area("Причина отказа — если есть")

        submitted = st.form_submit_button("Добавить карточку")
        if submitted:
            new_job = {
                "id": int(datetime.now().timestamp()*1000),
                "area": area or "",
                "source": source or "",
                "organization": organization or "",
                "position": position or "",
                "vacancy_link": vacancy_link or "",
                "date_applied": str(date_applied),
                "how_submitted": how_submitted or "",
                "status": status,
                "date_response": str(date_response) if date_response else "",
                "answer": answer_text or "",
                "refusal_reason": refusal_reason or "",
                "created_at": str(datetime.now())
            }
            db.setdefault("jobs", []).append(new_job)
            save_db(db)
            st.success("Карточка добавлена")

# PAGE: List / Edit jobs
elif page == "Список заявок":
    st.header("Список карточек")
    jobs_df = pd.DataFrame(db.get("jobs", []))
    if jobs_df.empty:
        st.info("База пуста — добавьте первую заявку на странице 'Добавить заявку'.")
    else:
        # Filters
        col1, col2, col3 = st.columns(3)
        with col1:
            area_filter = st.multiselect("Область", options=db.get("areas", DEFAULT_AREAS), default=None)
        with col2:
            status_filter = st.multiselect("Статус", options=STATUS_OPTIONS, default=None)
        with col3:
            source_filter = st.text_input("Фильтр по источнику (частичный текст)")

        df = jobs_df.copy()
        if area_filter:
            df = df[df["area"].isin(area_filter)]
        if status_filter:
            df = df[df["status"].isin(status_filter)]
        if source_filter:
            df = df[df["source"].str.contains(source_filter, case=False, na=False)]

        st.write(f"Найдено {len(df)} заявок")
        # Show a compact table
        st.dataframe(df.sort_values("date_applied", ascending=False).reset_index(drop=True))

        # Allow selecting a job to view/edit
        ids = df["id"].tolist()
        sel = st.selectbox("Выбрать заявку для просмотра/редактирования (по id)", [None]+ids)
        if sel:
            job = next((j for j in db["jobs"] if j["id"]==sel), None)
            if job:
                st.subheader("Просмотр / редактирование")
                with st.form("edit_job"):
                    # Reuse same input style
                    area = st.selectbox("Область", db.get("areas", DEFAULT_AREAS), index=db.get("areas", DEFAULT_AREAS).index(job.get("area")) if job.get("area") in db.get("areas", DEFAULT_AREAS) else 0)
                    source = st.text_input("Источник", value=job.get("source", ""))
                    organization = st.text_input("Организация", value=job.get("organization", ""))
                    position = st.text_input("Должность", value=job.get("position", ""))
                    vacancy_link = st.text_input("Ссылка на вакансию", value=job.get("vacancy_link", ""))
                    date_applied = st.date_input("Дата подачи", value=pd.to_datetime(job.get("date_applied", datetime.today())).date())
                    how_submitted = st.text_input("Как подана", value=job.get("how_submitted", ""))
                    status = st.selectbox("Статус", STATUS_OPTIONS, index=STATUS_OPTIONS.index(job.get("status", STATUS_OPTIONS[0])))
                    date_response_val = job.get("date_response", "")
                    has_resp = bool(date_response_val)
                    if st.checkbox("Есть дата ответа", value=has_resp):
                        if has_resp:
                            date_response = st.date_input("Дата ответа", value=pd.to_datetime(date_response_val).date())
                        else:
                            date_response = st.date_input("Дата ответа")
                    else:
                        date_response = ""
                    answer_text = st.text_area("Ответ", value=job.get("answer", ""))
                    refusal_reason = st.text_area("Причина отказа", value=job.get("refusal_reason", ""))

                    save_btn = st.form_submit_button("Сохранить изменения")
                    delete_btn = st.form_submit_button("Удалить заявку")

                if save_btn:
                    job.update({
                        "area": area,
                        "source": source,
                        "organization": organization,
                        "position": position,
                        "vacancy_link": vacancy_link,
                        "date_applied": str(date_applied),
                        "how_submitted": how_submitted,
                        "status": status,
                        "date_response": str(date_response) if date_response else "",
                        "answer": answer_text,
                        "refusal_reason": refusal_reason,
                        "updated_at": str(datetime.now())
                    })
                    save_db(db)
                    st.success("Изменения сохранены")
                if delete_btn:
                    db["jobs"] = [j for j in db["jobs"] if j["id"]!=sel]
                    save_db(db)
                    st.warning("Заявка удалена")

# PAGE: Statistics
elif page == "Статистика":
    st.header("Интерактивная статистика")
    jobs_df = pd.DataFrame(db.get("jobs", []))
    if jobs_df.empty:
        st.info("Нет данных для статистики — добавьте заявки")
    else:
        # Controls for metrics
        metric = st.selectbox("Что считать", ["Число поданных заявок", "Число откликов (в которых есть 'answer')", "Процент откликов от поданных"]) 
        group_by = st.multiselect("Группировать по", ["area", "source", "status", "how_submitted"], default=["area"])
        # Date range
        jobs_df["date_applied_dt"] = pd.to_datetime(jobs_df["date_applied"], errors='coerce')
        min_date = jobs_df["date_applied_dt"].min().date()
        max_date = jobs_df["date_applied_dt"].max().date()
        date_range = st.date_input("Диапазон дат подачи", [min_date, max_date])

        df = jobs_df[(jobs_df["date_applied_dt"].dt.date >= date_range[0]) & (jobs_df["date_applied_dt"].dt.date <= date_range[1])]

        if metric == "Число поданных заявок":
            agg = df.groupby(group_by).size().reset_index(name="count")
            st.write(agg)
            chart = alt.Chart(agg).mark_bar().encode(x=alt.X(''.join(group_by)+':N', title=', '.join(group_by)), y='count:Q') if len(group_by)==1 else alt.Chart(agg).mark_bar().encode(x=alt.X(group_by[0]+':N', title=group_by[0]), y='count:Q', color=group_by[1] if len(group_by)>1 else None)
            st.altair_chart(chart, use_container_width=True)
        elif metric == "Число откликов (в которых есть 'answer')":
            df_resp = df[df["answer"].str.strip().astype(bool)]
            agg = df_resp.groupby(group_by).size().reset_index(name="responses")
            st.write(agg)
            chart = alt.Chart(agg).mark_bar().encode(x=alt.X(group_by[0]+':N', title=group_by[0]), y='responses:Q')
            st.altair_chart(chart, use_container_width=True)
        else:
            # percent responses
            total = df.groupby(group_by).size().reset_index(name="total")
            responded = df[df["answer"].str.strip().astype(bool)].groupby(group_by).size().reset_index(name="responded")
            merged = pd.merge(total, responded, on=group_by, how='left').fillna(0)
            merged['pct'] = (merged['responded']/merged['total']*100).round(1)
            st.write(merged)
            chart = alt.Chart(merged).mark_bar().encode(x=alt.X(group_by[0]+':N', title=group_by[0]), y='pct:Q')
            st.altair_chart(chart, use_container_width=True)

# PAGE: Import / Export
elif page == "Импорт/Экспорт":
    st.header("Импорт и экспорт базы")
    st.write("Экспорт: сохраните локально копию базы")
    if st.button("Скачать JSON" ): 
        st.download_button("Скачать jobs_db.json", data=json.dumps(db, ensure_ascii=False, indent=2), file_name="jobs_db.json", mime="application/json")
    if st.button("Скачать CSV (все заявки)" ):
        df = pd.DataFrame(db.get("jobs", []))
        csv = df.to_csv(index=False)
        st.download_button("Скачать CSV", data=csv, file_name="jobs.csv", mime="text/csv")

    st.write("Импорт: загрузите JSON или CSV для замены или слияния с текущей базой")
    uploaded = st.file_uploader("Загрузить JSON/CSV", type=["json","csv"])
    if uploaded is not None:
        if uploaded.name.endswith('.json'):
            new_db = json.load(uploaded)
            if "jobs" in new_db:
                if st.checkbox("Заменить текущую базу (иначе будет слияние)"):
                    db = new_db
                else:
                    db.setdefault("jobs", []).extend(new_db.get("jobs", []))
                save_db(db)
                st.success("Импорт завершен")
        else:
            df_new = pd.read_csv(uploaded)
            # convert to records
            recs = df_new.to_dict(orient='records')
            if st.checkbox("Заменить текущую базу (иначе будет слияние)"):
                db["jobs"] = recs
            else:
                db.setdefault("jobs", []).extend(recs)
            save_db(db)
            st.success("CSV импортирован")

# Footer
st.sidebar.markdown("---")
st.sidebar.write("Версия: 1.0 — простая версия Job tracker\nСохранение в jobs_db.json в каталоге приложения.")

# End of app
