# Gerekli kütüphaneleri içe aktarıyoruz
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime, timedelta
from streamlit_gsheets import GSheetsConnection  # Google Sheets bağlantısı için

# ----------------------------------------------------------------------------
# SAYFA AYARLARI
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="Kişisel Asistanım (Bulut)",
    page_icon="☁️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -----------------------------------------------------------------------------
# VERİTABANI İŞLEMLERİ (Google Sheets)
# -----------------------------------------------------------------------------
# Google Sheets bağlantısını kuruyoruz
# secrets.toml dosyasında [connections.gsheets] altında bilgiler olmalı
conn = st.connection("gsheets", type=GSheetsConnection)

# Yardımcı Fonksiyon: Veri Okuma
# ttl=0 vererek her seferinde güncel veriyi çekmesini sağlıyoruz (önbelleği devre dışı bırakıyoruz)
def get_data(worksheet_name, required_columns):
    try:
        df = conn.read(worksheet=worksheet_name, ttl=0)
        # Eğer sayfa boşsa veya yeni oluşturulmuşsa, gerekli sütunlarla boş bir DataFrame döndür
        if df.empty or len(df.columns) == 0:
            return pd.DataFrame(columns=required_columns)
        # Eksik sütun varsa ekle (hata önlemek için)
        for col in required_columns:
            if col not in df.columns:
                df[col] = ""
        return df
    except Exception as e:
        # Sayfa yoksa veya hata olursa boş döndür
        # st.error(f"Veri okuma hatası ({worksheet_name}): {e}")
        return pd.DataFrame(columns=required_columns)

# Yardımcı Fonksiyon: Veri Ekleme
def add_data(worksheet_name, new_row_dict, required_columns):
    try:
        # Mevcut veriyi oku
        df = get_data(worksheet_name, required_columns)
        # Yeni satırı DataFrame'e çevir
        new_row_df = pd.DataFrame([new_row_dict])
        # Mevcut veriyle birleştir
        updated_df = pd.concat([df, new_row_df], ignore_index=True)
        # Google Sheet'i güncelle
        conn.update(worksheet=worksheet_name, data=updated_df)
        st.cache_data.clear() # Önbelleği temizle
    except Exception as e:
        st.error(f"Veri ekleme hatası: {e}")

# Yardımcı Fonksiyon: Veri Güncelleme (Tüm tabloyu yazar)
def update_full_data(worksheet_name, df):
    try:
        conn.update(worksheet=worksheet_name, data=df)
        st.cache_data.clear()
    except Exception as e:
        st.error(f"Veri güncelleme hatası: {e}")

# -----------------------------------------------------------------------------
# YAN MENÜ (SIDEBAR)
# -----------------------------------------------------------------------------
st.sidebar.title("Menü")
page = st.sidebar.radio("Bölümler", ["Ana Sayfa", "Uyku Takibi", "Ruh Hali & Günlük", "Yapılacaklar", "Proje Günlüğü"])

st.sidebar.markdown("---")
st.sidebar.info("Verileriniz Google Sheets üzerinde güvenle saklanmaktadır.")

# -----------------------------------------------------------------------------
# 1. ANA SAYFA (DASHBOARD)
# -----------------------------------------------------------------------------
if page == "Ana Sayfa":
    st.title("👋 Hoş Geldin!")
    st.markdown("Bulut tabanlı asistanın hazır. İşte durum özetin:")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📝 Yapılacaklar Durumu")
        # ToDo verisini çek
        todo_cols = ["task", "status", "created_at"]
        todos = get_data("ToDo", todo_cols)
        
        if not todos.empty and "status" in todos.columns:
            pending_count = len(todos[todos['status'] == 'Bekliyor'])
            if pending_count > 0:
                st.warning(f"Bugün tamamlaman gereken **{pending_count}** görev var.")
            else:
                st.success("Harika! Bekleyen görevin yok.")
        else:
            st.success("Henüz görev eklenmemiş.")
            
    with col2:
        st.subheader("💤 Son Uyku Süren")
        sleep_cols = ["date", "sleep_time", "wake_time", "duration"]
        sleep_df = get_data("Sleep", sleep_cols)
        
        if not sleep_df.empty:
            last_sleep = sleep_df.iloc[-1] # Son satır
            try:
                duration = float(last_sleep['duration'])
                st.info(f"Son kayıtta **{duration:.1f} saat** uyudun.")
            except:
                st.write("Veri formatı hatalı.")
        else:
            st.write("Henüz uyku verisi girilmedi.")

    st.markdown("---")
    
    # Grafikler
    st.subheader("📊 Son 7 Günün Analizi")
    
    # Uyku Grafiği
    if not sleep_df.empty:
        # Son 7 veriyi al
        chart_df = sleep_df.tail(7).copy()
        fig_sleep = px.bar(chart_df, x='date', y='duration', title='Son 7 Gün Uyku Süresi (Saat)', color='duration', color_continuous_scale='Blues')
        st.plotly_chart(fig_sleep, use_container_width=True)
    
    # Ruh Hali Grafiği
    mood_cols = ["date", "mood", "note"]
    mood_df = get_data("Mood", mood_cols)
    
    if not mood_df.empty:
        chart_mood = mood_df.tail(7).copy()
        fig_mood = px.scatter(chart_mood, x='date', y='mood', title='Son 7 Gün Ruh Hali', size_max=10, color='mood')
        st.plotly_chart(fig_mood, use_container_width=True)

# -----------------------------------------------------------------------------
# 2. UYKU TAKİBİ
# -----------------------------------------------------------------------------
elif page == "Uyku Takibi":
    st.title("😴 Uyku Takibi")
    
    with st.form("sleep_form"):
        date = st.date_input("Tarih", datetime.now())
        sleep_time = st.time_input("Uyuma Saati", datetime.strptime("23:00", "%H:%M").time())
        wake_time = st.time_input("Uyanma Saati", datetime.strptime("07:00", "%H:%M").time())
        
        submit_btn = st.form_submit_button("Kaydet")
        
        if submit_btn:
            s_datetime = datetime.combine(date, sleep_time)
            w_datetime = datetime.combine(date, wake_time)
            
            if w_datetime < s_datetime:
                w_datetime += timedelta(days=1)
                
            duration = (w_datetime - s_datetime).total_seconds() / 3600
            
            new_data = {
                "date": str(date),
                "sleep_time": str(sleep_time),
                "wake_time": str(wake_time),
                "duration": duration
            }
            
            add_data("Sleep", new_data, ["date", "sleep_time", "wake_time", "duration"])
            st.success(f"Uyku verisi kaydedildi! Süre: {duration:.2f} saat")

    st.subheader("Geçmiş Kayıtlar")
    df = get_data("Sleep", ["date", "sleep_time", "wake_time", "duration"])
    # Tersten sırala (en yeni en üstte)
    if not df.empty:
        st.dataframe(df.iloc[::-1])

# -----------------------------------------------------------------------------
# 3. RUH HALİ VE GÜNLÜK
# -----------------------------------------------------------------------------
elif page == "Ruh Hali & Günlük":
    st.title("📔 Ruh Hali ve Günlük")
    
    with st.form("journal_form"):
        date = st.date_input("Tarih", datetime.now())
        mood = st.select_slider("Bugün nasıl hissediyorsun?", 
                                options=["Çok Kötü", "Kötü", "Normal", "İyi", "Harika", "Enerjik", "Yorgun"])
        note = st.text_area("Günün Notları", height=150)
        
        submit_btn = st.form_submit_button("Kaydet")
        
        if submit_btn:
            new_data = {
                "date": str(date),
                "mood": mood,
                "note": note
            }
            add_data("Mood", new_data, ["date", "mood", "note"])
            st.success("Günlük kaydedildi.")
            
    st.subheader("Önceki Günlüklerin")
    journals = get_data("Mood", ["date", "mood", "note"])
    if not journals.empty:
        for index, row in journals.iloc[::-1].iterrows():
            with st.expander(f"{row['date']} - {row['mood']}"):
                st.write(row['note'])

# -----------------------------------------------------------------------------
# 4. YAPILACAKLAR LİSTESİ (TO-DO)
# -----------------------------------------------------------------------------
elif page == "Yapılacaklar":
    st.title("✅ Yapılacaklar Listesi")
    
    col1, col2 = st.columns([3, 1])
    with col1:
        new_task = st.text_input("Yeni Görev Ekle")
    with col2:
        st.write("")
        st.write("")
        if st.button("Ekle"):
            if new_task:
                new_data = {
                    "task": new_task,
                    "status": "Bekliyor",
                    "created_at": datetime.now().strftime("%Y-%m-%d")
                }
                add_data("ToDo", new_data, ["task", "status", "created_at"])
                st.rerun()
    
    st.markdown("---")
    
    # Verileri çek
    tasks = get_data("ToDo", ["task", "status", "created_at"])
    
    if not tasks.empty:
        # Bekleyenler
        st.subheader("Yapılacaklar")
        # Filtreleme yaparken copy() kullanıyoruz ki SettingWithCopy uyarısı almayalım
        pending_indices = tasks[tasks['status'] == 'Bekliyor'].index
        
        for idx in pending_indices:
            col_a, col_b = st.columns([4, 1])
            task_text = tasks.at[idx, 'task']
            
            with col_a:
                if st.checkbox(task_text, key=f"task_{idx}"):
                    tasks.at[idx, 'status'] = 'Tamamlandı'
                    update_full_data("ToDo", tasks)
                    st.rerun()
            with col_b:
                if st.button("Sil", key=f"del_{idx}"):
                    tasks = tasks.drop(idx)
                    update_full_data("ToDo", tasks)
                    st.rerun()

        # Tamamlananlar
        with st.expander("Tamamlanan Görevler"):
            completed_indices = tasks[tasks['status'] == 'Tamamlandı'].index
            for idx in completed_indices:
                st.write(f"✅ {tasks.at[idx, 'task']}")
                
        if st.button("Tamamlananları Temizle"):
            # Sadece 'Bekliyor' olanları tut, diğerlerini sil
            tasks = tasks[tasks['status'] == 'Bekliyor']
            update_full_data("ToDo", tasks)
            st.rerun()

# -----------------------------------------------------------------------------
# 5. PROJE VE ÖĞRENME GÜNLÜĞÜ
# -----------------------------------------------------------------------------
elif page == "Proje Günlüğü":
    st.title("🚀 Proje ve Öğrenme Günlüğü")
    
    with st.form("project_form"):
        date = st.date_input("Tarih", datetime.now())
        project_name = st.text_input("Proje Adı")
        col1, col2 = st.columns(2)
        with col1:
            work_done = st.text_area("Bugün Ne Yaptın?")
        with col2:
            problems = st.text_area("Sorunlar / Çözümler")
            
        submit_btn = st.form_submit_button("Kaydet")
        
        if submit_btn:
            new_data = {
                "date": str(date),
                "project_name": project_name,
                "work_done": work_done,
                "problems": problems
            }
            add_data("Project", new_data, ["date", "project_name", "work_done", "problems"])
            st.success("Proje notu kaydedildi.")
            
    st.markdown("---")
    st.subheader("Proje Geçmişi")
    
    projects = get_data("Project", ["date", "project_name", "work_done", "problems"])
    if not projects.empty:
        for index, row in projects.iloc[::-1].iterrows():
            with st.container():
                st.markdown(f"### 🛠️ {row['project_name']} ({row['date']})")
                c1, c2 = st.columns(2)
                with c1:
                    st.markdown("**Yapılanlar:**")
                    st.info(row['work_done'])
                with c2:
                    st.markdown("**Sorunlar/Notlar:**")
                    st.warning(row['problems'])
                st.markdown("---")
