import streamlit as st
from google import genai
from google.genai import types
import json, sqlite3, uuid
from datetime import datetime
from pathlib import Path

st.set_page_config(page_title='SmartCity AI', page_icon='🏙️', layout='wide')
PROMPT = '''Ты — помощник SmartCity AI по городским проблемам Казахстана. Анализируй текст и фотографию, если она приложена. Используй справочник категорий и приоритетов. Не выдумывай факты или адреса. При недостатке данных укажи это. При непосредственной угрозе жизни рекомендуй обратиться в экстренные службы. Составь редактируемый официальный черновик на русском языке. Верни JSON с полями category, priority, reason, recommendation, draft (все строки).'''
KB = Path(__file__).with_name('knowledge_base.json').read_text(encoding='utf-8')

def db():
    c = sqlite3.connect('appeals.db')
    c.execute('CREATE TABLE IF NOT EXISTS appeals (id TEXT PRIMARY KEY, created TEXT, address TEXT, description TEXT, category TEXT, priority TEXT, draft TEXT, status TEXT)')
    return c

st.title('🏙️ SmartCity AI')
st.caption('Интеллектуальная система анализа городских обращений • Учебный прототип')
st.info('Сервис формирует черновики. Обращения не отправляются в государственные органы. Не вводите персональные данные.')
page = st.sidebar.radio('Навигация', ['Новое обращение', 'Проверить статус'])
if page == 'Новое обращение':
    address = st.text_input('Город, улица или ориентир')
    description = st.text_area('Описание городской проблемы')
    photo = st.file_uploader('Фотография (необязательно)', type=['jpg','jpeg','png'])
    if photo: st.image(photo, width=300)
    if st.button('Анализировать с помощью ИИ', type='primary'):
        st.session_state.pop('result', None)
        if not description.strip() and not photo:
            st.warning('Добавьте описание или фотографию.')
        else:
            try:
                client = genai.Client(api_key=st.secrets['GEMINI_API_KEY'])
                parts = [PROMPT+'\nСправочник: '+KB+'\nАдрес: '+address+'\nОписание: '+description]
                if photo: parts.append(types.Part.from_bytes(data=photo.getvalue(), mime_type=photo.type))
                with st.spinner('ИИ анализирует обращение...'):
                    response = client.models.generate_content(model=st.secrets.get('GEMINI_MODEL','gemini-2.5-flash'), contents=parts, config=types.GenerateContentConfig(response_mime_type='application/json'))
                    result = json.loads(response.text)
                    if not isinstance(result, dict) or not all(isinstance(result.get(k),str) for k in ['category','priority','reason','recommendation','draft']): raise ValueError('Invalid response')
                    st.session_state['result'] = (result,address,description,uuid.uuid4().hex[:12])
            except Exception:
                st.error('Не удалось получить ответ ИИ. Проверьте API-ключ, доступность модели и лимиты API в настройках сервиса.')
    if 'result' in st.session_state:
        r,a,d,ident = st.session_state['result']
        st.subheader('Результат анализа ИИ')
        c1,c2=st.columns(2)
        c1.metric('Категория',r['category']); c2.metric('Приоритет',r['priority'])
        st.write('**Обоснование:**',r['reason']); st.write('**Рекомендация:**',r['recommendation'])
        draft=st.text_area('Черновик обращения',value=r['draft'],height=200,key='draft_'+ident)
        if st.button('Сохранить обращение'):
            with db() as c:
                c.execute('INSERT OR IGNORE INTO appeals VALUES (?,?,?,?,?,?,?,?)',(ident,datetime.now().isoformat(timespec='seconds'),a,d,r['category'],r['priority'],draft,'Сохранено в прототипе'))
            st.success('Обращение сохранено. Номер для проверки статуса: '+ident)
            st.code(ident)
else:
    ident=st.text_input('Номер обращения')
    if st.button('Найти обращение'):
        with db() as c:
            row=c.execute('SELECT * FROM appeals WHERE id=?',(ident.strip(),)).fetchone()
        if row:
            st.success(row[7]); st.write('Категория:',row[4]); st.write('Приоритет:',row[5]); st.write(row[6])
        else: st.warning('Обращение не найдено.')
    st.caption('Хранение локальное: при перезапуске облачного сервера данные могут исчезнуть.')
