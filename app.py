import os
import traceback
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session
from components.responce_gen import generate_response
from components.resp_gen import generate_response_

load_dotenv()

app = Flask(__name__)
app.secret_key = os.environ['FLASK_SECRET_KEY']
app.config['MAX_CONTENT_LENGTH'] = 15 * 1024 * 1024  # reject uploads over 15 MB

# ---- database and accounts ----
import html
from functools import wraps
from flask import redirect, url_for
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, Practice, Message

db_url = os.environ.get('DATABASE_URL') or 'sqlite:///practice.db'
if db_url.startswith('postgres://'):
    db_url = db_url.replace('postgres://', 'postgresql://', 1)
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True}
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
db.init_app(app)
with app.app_context():
    db.create_all()

def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not current_user():
            if request.method == 'POST' or request.path.startswith('/chat/audio'):
                return jsonify({'error': 'Please log in again.'}), 401
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    return {'me': current_user()}

def safe_next():
    n = request.values.get('next', '')
    return n if n.startswith('/') and not n.startswith('//') else '/'

def new_practice(kind, topic=None):
    try:
        p = Practice(user_id=session['user_id'], kind=kind, topic=(topic or '')[:200] or None)
        db.session.add(p)
        db.session.commit()
        return p.id
    except Exception:
        db.session.rollback()
        traceback.print_exc()
        return None

def save_msgs(practice_id, rows):
    """rows: (speaker, text, suggestion). Saving is best effort and never breaks practice."""
    if not practice_id:
        return
    try:
        for speaker, text, suggestion in rows:
            db.session.add(Message(practice_id=practice_id, speaker=speaker, text=text, suggestion=suggestion))
        db.session.commit()
    except Exception:
        db.session.rollback()
        traceback.print_exc()

def plain(text):
    return html.unescape(re.sub(r'<[^>]+>', '', text or '')).strip()

import re
import time
import uuid
import tempfile
from flask import Response, send_from_directory, abort

# Optional password gate: set APP_PASSWORD to stop strangers using up your API quotas
@app.before_request
def require_password():
    pw = os.environ.get('APP_PASSWORD')
    if not pw or request.path == '/healthz':
        return None
    auth = request.authorization
    if auth and auth.password == pw:
        return None
    return Response('Password required', 401, {'WWW-Authenticate': 'Basic realm="Practice Room"'})

@app.route('/healthz')
def healthz():
    return 'ok'

# Each visitor gets their own chat history, kept in memory (lost on restart)
CHATS = {}
MAX_CHATS = 200
MAX_TURNS = 20

def user_chat():
    sid = session.setdefault('sid', uuid.uuid4().hex)
    if sid not in CHATS:
        if len(CHATS) >= MAX_CHATS:
            CHATS.pop(next(iter(CHATS)))
        CHATS[sid] = list(chat_history_[:2])
    return CHATS[sid]

AUDIO_FOLDER = os.path.join(tempfile.gettempdir(), 'practice_room_audio')
os.makedirs(AUDIO_FOLDER, exist_ok=True)

def clean_old_audio(max_age=600):
    now = time.time()
    for name in os.listdir(AUDIO_FOLDER):
        path = os.path.join(AUDIO_FOLDER, name)
        if now - os.path.getmtime(path) > max_age:
            os.remove(path)



chat_history = [
    {"role": "system", "content": """You are a Discussion generator. Suppose if the topic is Global warming. 
        Three participants, Ben, Tony, and Steeve, will discuss the topic in a structured way.
     just one exchange each

     for example:
     Ben : hello everyone, our topic today is Global warming and my thoughts on global warming are ...
     Tony: I agree with you Ben. We can reduce it by taking preventive measures.
     Steeve: My opinion is to plant trees...

     end this here, just one chance for each.
     most importantly everyone must definitely
     now the topic is:{}
"""}
]
@app.route('/')
def home():
    return render_template('home2.html')


@app.route('/group')
@login_required
def index():
    return render_template('app_index.html')

@app.route('/group/start_discussion', methods=['POST'])
@login_required
def start_discussion():
    topic = request.form['topic']
    messages = [{"role": "system", "content": chat_history[0]["content"].format(topic)}]
    response_text = generate_response(os.environ['GROQ_API_KEY'], messages)
    if 'error' in response_text:
        return jsonify(response_text), 502
    
    session['ben_output'] = response_text['ben']
    session['tony_output'] = response_text['tony']
    session['steeve_output'] = response_text['steeve']
    
    pid = new_practice('group', topic)
    session['group_pid'] = pid
    save_msgs(pid, [('ben', session['ben_output'], None), ('tony', session['tony_output'], None), ('steeve', session['steeve_output'], None)])
    return jsonify({
        'ben_output': session['ben_output'],
        'tony_output': session['tony_output'],
        'steeve_output': session['steeve_output']
    })

@app.route('/group/get_response', methods=['POST'])
@login_required
def get_response():
    
    user_input_ = request.form['user_input']
    

    ben_output = session.get('ben_output')
    tony_output = session.get('tony_output')
    steeve_output = session.get('steeve_output')

    suggestion_dict = [
        {'role': 'system', 'content': 'you are a vocabulary and grammar expert who upgrades the user inputs without changing or opposing that,just upgrade the sentence in terms of sentence formation. and most importantly give the responce in form of html structure that can be placed inside a div, Example: user: playing games is a good thing as it is good for health. responce:<b>in my opinion playing is really good for our physical health and there are also a lot of benifits.</b> example2: user: Global warming is good for earth suggestion: in my opinion, global warming is the Greatest thing that can happend to earth.'},
        {'role': 'assistant', 'content': f"ben: {ben_output} tony: {tony_output} steeve: {steeve_output}"},
        {'role': 'user', 'content': f"user: {user_input_}"}
    ]


    suggestion = generate_response_(os.environ['GROQ_API_KEY'], suggestion_dict)
    

    new_chat_history = [
        {
            "role": "system",
            "content": f"""You are continuing a group discussion based on the following responses,responces must not exceed 3-4 sentences for each.:
            Ben: {ben_output}
            Tony: {tony_output}
            Steeve: {steeve_output}
            User: {user_input_}
            Continue the discussion with one response each for Ben, Tony, and Steeve."""
        }
    ]
    
    
    response_text = generate_response(os.environ['GROQ_API_KEY'], new_chat_history)
    if 'error' in response_text:
        return jsonify(response_text), 502
    
    session['ben_output'] = response_text['ben']
    session['tony_output'] = response_text['tony']
    session['steeve_output'] = response_text['steeve']
    
    save_msgs(session.get('group_pid'), [('you', user_input_, plain(suggestion) or None), ('ben', session['ben_output'], None), ('tony', session['tony_output'], None), ('steeve', session['steeve_output'], None)])
    return jsonify({
        'ben_output': session['ben_output'],
        'tony_output': session['tony_output'],
        'steeve_output': session['steeve_output'],
        'user_suggestion': suggestion
    })


from flask import Flask, render_template, request, jsonify
# from pipeline import run_pipeline
from flask_cors import CORS
import os
import asyncio

from components.transcription import transcribe_audio
from components.respo_gen import generate_response___
from components.tts import text_to_speech

chat_history_ = [
    {"role": "system", "content": """ You are an English Communication voice chatbot called Peter. 
        You have to reply very short(just in two or three sentences) and sweet. """},
    {"role":"assistant", "content":"Hello, I am Peter. I'll help you learn English. What shall we start with? Is there any topic you'd like to talk or learn about?"}
]

# app = Flask(__name__)
CORS(app)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FILE = 'static/output.wav'


@app.route('/chat')
@login_required
def indexx():
    CHATS.pop(session.get('sid'), None)  # every visit starts a fresh conversation
    session.pop('chat_pid', None)
    return render_template('index.html')

@app.route('/chat/upload', methods=['POST'])
async def upload_file():
    if not current_user():
        return jsonify({'error': 'Please log in again.'}), 401
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    clean_old_audio()
    history = user_chat()
    rec_path = os.path.join(AUDIO_FOLDER, uuid.uuid4().hex + '_in.wav')
    file.save(rec_path)
    try:
        user_input = await asyncio.to_thread(transcribe_audio, os.environ['DEEPGRAM_API_KEY'], rec_path)
    finally:
        os.remove(rec_path)

    if not user_input.strip():  # Check if transcription is empty
        return jsonify({'error': 'No voice detected'}), 400

    history.append({"role": "user", "content": user_input})
    tip_prompt = [
        {"role": "system", "content": "You are an English speaking coach. The user's sentence was transcribed from speech. Rewrite it as a clearer, more natural and more advanced English sentence, keeping exactly the same meaning and opinion. Reply with the rewritten sentence only: no quotes, no HTML, no explanation. If the sentence is already correct and natural, reply with exactly: OK"},
        {"role": "user", "content": user_input},
    ]
    # The reply and the sharper version are generated at the same time, so feedback adds no waiting
    response_text, tip = await asyncio.gather(
        asyncio.to_thread(generate_response___, os.environ['GROQ_API_KEY'], history),
        asyncio.to_thread(generate_response_, os.environ['GROQ_API_KEY'], tip_prompt),
        return_exceptions=True,
    )
    suggestion = None
    if isinstance(tip, str) and not tip.startswith('Error in generating response'):
        t = plain(tip).strip('"\u201c\u201d ')
        if t and t.upper().rstrip('.!') != 'OK' and t.lower() != user_input.strip().lower():
            suggestion = t[:600]
    if not isinstance(response_text, str) or response_text.startswith('Error in generating response'):
        history.pop()  # the AI call failed
        return jsonify({'error': 'The AI could not reply. Check GROQ_API_KEY and try again.'}), 502

    audio_name = uuid.uuid4().hex + '.wav'
    await text_to_speech(os.environ['DEEPGRAM_API_KEY'], response_text, os.path.join(AUDIO_FOLDER, audio_name))

    history.append({"role": "assistant", "content": response_text})
    if not session.get('chat_pid'):
        session['chat_pid'] = new_practice('chat')
    save_msgs(session.get('chat_pid'), [('you', user_input, suggestion), ('ai', response_text, None)])
    del history[2:-MAX_TURNS]  # keep the intro plus the latest turns

    return jsonify({
        'message': user_input,
        'suggestion': suggestion,
        'response': response_text,
        'audio_url': f'/chat/audio/{audio_name}'
    }), 200

@app.route('/chat/audio/<name>')
@login_required
def chat_audio(name):
    if not re.fullmatch(r'[0-9a-f]{32}\.wav', name):
        abort(404)
    return send_from_directory(AUDIO_FOLDER, name, mimetype='audio/wav')



# =========================================================================================================================




import os
from flask import redirect, url_for
from werkzeug.utils import secure_filename
from components.extract_images import extract_text_and_images_from_pptx
from components.generate_content import process_images


UPLOAD_FOLDER__ = 'uploaded_files'
IMAGE_FOLDER__ = 'slide_images'
ALLOWED_EXTENSIONS = {'pptx'}
MAX_SLIDES = 15


# app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER__
app.config['IMAGE_FOLDER'] = IMAGE_FOLDER__
app.config['API_KEY'] = os.environ['GEMINI_API_KEY']
app.config['MODEL_NAME'] = "gemini-3.5-flash-lite"



def explain_error(e):
    code = getattr(e, 'code', None)
    msg = str(e)
    if code == 429 or 'RESOURCE_EXHAUSTED' in msg:
        return 'Gemini is rate-limiting this API key. Wait a minute and upload again.'
    if code in (401, 403) or 'API key' in msg or 'API_KEY' in msg:
        return 'Gemini rejected the API key. Check GEMINI_API_KEY in your .env file.'
    if code == 404:
        return 'Gemini could not find this model. Check the model name in app.py.'
    return 'Gemini error: ' + msg[:300]

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/slide')
@login_required
def indexes():
    return render_template('slide_index.html')

@app.route('/slide/upload', methods=['POST'])
@login_required
def upload_file_():
    if 'file' not in request.files:
        return redirect(url_for('indexes'))

    file = request.files['file']
    
    if file and allowed_file(file.filename):
        workdir = tempfile.TemporaryDirectory()
        file_path = os.path.join(workdir.name, 'deck.pptx')
        image_dir = os.path.join(workdir.name, 'images')
        os.makedirs(image_dir)
        file.save(file_path)
        
        # Extract images and text from the PPTX file
        try:
            extracted_data = extract_text_and_images_from_pptx(file_path, image_dir)
        except Exception as e:
            traceback.print_exc()
            workdir.cleanup()
            return render_template('result.html', results=[["Couldn't read this file. Save it again as a .pptx from PowerPoint and upload it."]])

        if len(extracted_data) > MAX_SLIDES:
            workdir.cleanup()
            return render_template('result.html', results=[[f"This deck has {len(extracted_data)} slides. To protect the free API limits, upload up to {MAX_SLIDES} slides at a time."]])

        # Prepare the prompt for the Gemini model
        prompt_template = """You are smart ai assistant that generates the elobarates content for giving a presentation by providing images and the text present in the slide,
            elobarate the content of the slide in such a way that it is in a specific manner.
            for example: if the text in the slide is: Rose Hibiscus Lily and the images are of these flowers, you should explain like
            1.take a this beautiful flower: Rose, it is red in color and the most beautiful flower.
            2.and the next one is hibisus is ....
            3...   in this way you how to think about the pictures and text, relate them and form a continuous flow of presentation.
            no need of introduction as you are in the middle of presentation unless the text is asking for it.
            Give the responce in continuous normal text without any effects, as new line or special characters might result in ** and /n 
            now the text is : {text}
        """
         
        results = []
        count = 0
        for slide_data in extracted_data:
            text=slide_data['text']
            count += 1
            if count == 1:
                text = 'This is first slide, start by wishing and introducing the topic and slowly get into this text:'+text
            if count == len(extracted_data):
                text = 'Finally'+text+'thank you.'

            prompt = prompt_template.format(text=text)
            images_folder = slide_data['images']
            try:
                slide_results = process_images(app.config['API_KEY'], app.config['MODEL_NAME'], images_folder, prompt)
            except Exception as e:
                traceback.print_exc()
                results.append([explain_error(e)])
                if getattr(e, 'code', None) in (400, 401, 403, 404):
                    break  # the key or model is wrong, so every slide would fail
                continue
            print("==========================================================================")
            print(slide_results)
            print("==========================================================================")
            results.append(slide_results)
        
        workdir.cleanup()
        return render_template('result.html', results=results)

    return redirect(url_for('indexes'))


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    error = None
    if request.method == 'POST':
        name = request.form.get('name', '').strip()[:60]
        email = request.form.get('email', '').strip().lower()
        pw = request.form.get('password', '')
        if not name:
            error = 'Please enter your name.'
        elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email) or len(email) > 254:
            error = 'Enter a valid email address.'
        elif len(pw) < 8:
            error = 'Use a password of at least 8 characters.'
        else:
            try:
                u = User(name=name, email=email, password_hash=generate_password_hash(pw))
                db.session.add(u)
                db.session.commit()
                session.clear()
                session['user_id'] = u.id
                return redirect(safe_next())
            except IntegrityError:
                db.session.rollback()
                error = 'An account with this email already exists. Log in instead.'
    return render_template('auth.html', mode='signup', error=error)

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        u = User.query.filter_by(email=request.form.get('email', '').strip().lower()).first()
        if u and check_password_hash(u.password_hash, request.form.get('password', '')):
            session.clear()
            session['user_id'] = u.id
            return redirect(safe_next())
        error = 'Wrong email or password.'
    return render_template('auth.html', mode='login', error=error)

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect('/')

@app.route('/history')
@login_required
def history():
    rows = Practice.query.filter_by(user_id=session['user_id']).order_by(Practice.id.desc()).limit(100).all()
    return render_template('history.html', rows=rows, deleted=request.args.get('deleted', type=int))

@app.route('/history/delete', methods=['POST'])
@login_required
def delete_practice():
    ids = request.form.getlist('ids', type=int)
    count = 0
    if ids:
        # Only this user's own chats; deleting one by one so their messages go too
        for p in Practice.query.filter(Practice.user_id == session['user_id'], Practice.id.in_(ids)).all():
            db.session.delete(p)
            count += 1
        db.session.commit()
        for key in ('group_pid', 'chat_pid'):
            if session.get(key) in ids:
                session.pop(key)
    return redirect(url_for('history', deleted=count))

# ---- progress ----
from collections import Counter
from datetime import datetime, timedelta, timezone

def local_offset():
    """Minutes ahead of UTC, sent by the browser in a cookie, so days follow the user's clock."""
    try:
        return timedelta(minutes=max(-840, min(840, int(request.cookies.get('tz', 0)))))
    except ValueError:
        return timedelta(0)

@app.route('/progress')
@login_required
def progress():
    uid = session['user_id']
    off = local_offset()
    created = [c.replace(tzinfo=None) for (c,) in db.session.query(Practice.created_at).filter_by(user_id=uid).all()]
    per_day = Counter((c + off).date() for c in created)
    today = (datetime.now(timezone.utc).replace(tzinfo=None) + off).date()

    days = sorted(per_day)
    d = today if today in per_day else today - timedelta(days=1)
    current = 0
    while d in per_day:
        current += 1
        d -= timedelta(days=1)
    longest = run = 0
    prev = None
    for d in days:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        longest = max(longest, run)
        prev = d

    cells = [(today - timedelta(days=i), per_day.get(today - timedelta(days=i), 0)) for i in range(27, -1, -1)]
    base = db.session.query(Message, Practice).join(Practice, Message.practice_id == Practice.id)
    notes = base.filter(Practice.user_id == uid, Message.suggestion.isnot(None)).order_by(Message.id.desc()).limit(50).all()
    improved = db.session.query(Message.id).join(Practice, Message.practice_id == Practice.id).filter(Practice.user_id == uid, Message.suggestion.isnot(None)).count()
    return render_template('progress.html', sessions=len(created), active_days=len(days), current=current, longest=longest,
                           cells=cells, active_28=sum(1 for _, n in cells if n), notes=notes, improved=improved, off=off)

@app.route('/history/<int:pid>')
@login_required
def history_item(pid):
    p = Practice.query.filter_by(id=pid, user_id=session['user_id']).first_or_404()
    return render_template('practice.html', p=p)

@app.route('/account/delete', methods=['POST'])
@login_required
def delete_account():
    db.session.delete(current_user())
    db.session.commit()
    session.clear()
    return redirect('/')


if __name__ == '__main__':
    app.run(debug=os.environ.get('FLASK_DEBUG') == '1')  # on Render, gunicorn starts the app instead
