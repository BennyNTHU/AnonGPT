from fastapi import FastAPI
import gradio as gr
from ..web_service import WebService

css = """
.form-title {
    font-size: 24px;
}

.gradio-md-link-center *:has(> a) {
    text-align: center;
}

.gradio-md-link-end *:has(> a) {
    text-align: end;
}
"""

js = """
function init() {
    class JsExecElement extends HTMLElement {
        constructor() {
            super();
        }

        connectedCallback() {
            const oncreated = this.getAttribute('oncreated');
            let delay = this.getAttribute('delay');
            if (oncreated) {
                try {
                    delay = parseInt(delay)
                    if (isNaN(delay)) delay = 0
                    // 执行代码
                    setTimeout(new Function(oncreated), delay);
                } catch (e) {
                    console.error('Failed:', e);
                }
            }
        }
    }
    window.customElements.define('js-exec', JsExecElement);
    window.__site_login = () => {
        const email = document.querySelector('input[type="email"]')?.value;
        const password = document.querySelector('input[type="password"]')?.value;
        fetch('/api/login', {
            method: 'post',
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ email, password })
        }).then(res => {
            return res.json();
        }).then(res => {
            if (res.status) location.href = "/";
            else console.log(res.message);
        }).catch(e => console.log(e));
    };
}
"""

def _check_field(value, msg):
    if value == None or len(value) <= 0:
        gr.Warning(msg)
        return False
    else: 
        return True

def login(email, password):
    if not _check_field(email, "請填入信箱"):
        return
    if not _check_field(password, "請填入密碼"):
        return
    web_srv = WebService()
    verify_success = web_srv.verify_user(email, password)
    if verify_success:
        return gr.update(value="<js-exec oncreated='window.__site_login()'></js-exec>")
    else:
        gr.Warning("帳號或密碼錯誤")
        return
    
def register(email, password):
    if not _check_field(email, "請填入信箱"):
        return
    if not _check_field(password, "請填入密碼"):
        return
    web_service = WebService()
    result = web_service.add_user(email, password)
    print(result)
    if result[0]:
        gr.Info("註冊成功，將在兩秒後跳轉至登入頁")
        return gr.update(value="<js-exec oncreated='location.href = `/login/`' delay='2000'></js-exec>")
    else:
        raise gr.Error(result[1])

def send_otp(email, request: gr.Request):
    if not _check_field(email, "請填入信箱"):
        return
    web_srv = WebService()
    result = web_srv.request_otp(email, request.request.client.host)
    if result[0]:
        gr.Info(result[1])
        return [gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(visible=True),
                gr.update(value="重新發送驗證碼")]
    else:
        gr.Warning(result[1])
        return

def reset_pw(email, password, pw_check, otp):
    if not _check_field(email, "請填入信箱"):
        return
    if not _check_field(password, "請填入密碼"):
        return
    if not _check_field(pw_check, "請填入確認密碼"):
        return
    if not _check_field(otp, "請填入驗證碼"):
        return
    if password != pw_check:
        gr.Warning("確認密碼不一致")
        return
    
    web_srv = WebService()
    result = web_srv.reset_pw(email, password, otp)
    if result[0]:
        gr.Info(result[1])
    else:
        gr.Warning(result[1])

def show_error(request: gr.Request):
    error = request.request.query_params.get('error')
    if error is not None and len(error) > 0:
        raise gr.Error(error)

with gr.Blocks(css=css, js=js) as gr_login:
    gr_login.load(show_error)
    with gr.Row(equal_height=False):
        with gr.Column(scale=1):
            ""
        with gr.Column(scale=4, variant="panel"):
            gr.Markdown(f"""# 登入""", elem_classes="form-title")
            email = gr.Textbox(label="登入", type="email")
            password = gr.Textbox(label="密碼", type="password")
            gr.Markdown(f"""### 忘記密碼?[重設密碼]({"/reset_pw/"})""", elem_classes="gradio-md-link-end")
            js_exec = gr.HTML(visible=False)
            submit = gr.Button("登入", icon="https://icons.getbootstrap.com/assets/icons/apple.svg")
            submit.click(login, [email, password], js_exec)
            gr.Markdown(f"""### 沒有帳號嗎?[試用](/)或[註冊](/register/)""", elem_classes="gradio-md-link-center")
        with gr.Column(scale=1):
            ""
            
with gr.Blocks(css=css, js=js) as gr_register:
    gr_register.load(show_error)
    with gr.Row(equal_height=False):
        with gr.Column(scale=1):
            ""
        with gr.Column(scale=4, variant="panel"):
            gr.Markdown(f"""# 註冊""", elem_classes="form-title")
            email = gr.Textbox(label="信箱")
            password = gr.Textbox(label="密碼", type="password")
            js_exec = gr.HTML(visible=False)
            submit = gr.Button("註冊", icon="https://icons.getbootstrap.com/assets/icons/apple.svg")
            submit.click(register, [email, password], js_exec)
            gr.Markdown(f"""### 前往[登入]({"/login/"})""", elem_classes="gradio-md-link-center")
        with gr.Column(scale=1):
            ""

with gr.Blocks(css=css, js=js) as gr_reset_pw:
    gr_reset_pw.load(show_error)
    with gr.Row(equal_height=False):
        with gr.Column(scale=1):
            ""
        with gr.Column(scale=4, variant="panel"):
            gr.Markdown(f"""# 重設密碼""", elem_classes="form-title")
            email = gr.Textbox(label="信箱", type="email")
            password = gr.Textbox(label="新密碼", type="password", visible=False)
            pw_check = gr.Textbox(label="確認密碼", type="password", visible=False)
            otp = gr.Textbox(label="驗證碼", type="text", visible=False)
            js_exec = gr.HTML(visible=False)
            send_otp_btn = gr.Button("發送驗證碼", icon="https://icons.getbootstrap.com/assets/icons/apple.svg")
            reset_btn = gr.Button("重設密碼", icon="https://icons.getbootstrap.com/assets/icons/apple.svg", visible=False)
            send_otp_btn.click(send_otp, email, [password, pw_check, otp, reset_btn, send_otp_btn])
            reset_btn.click(reset_pw, [email, password, pw_check, otp], None)
            gr.Markdown(f"""### 前往[登入]({"/login/"})""", elem_classes="gradio-md-link-center")
        with gr.Column(scale=1):
            ""

def mount_gradio_app_to_fastapi(app: FastAPI):
    app = gr.mount_gradio_app(app, gr_login, "/login/")
    app = gr.mount_gradio_app(app, gr_register, "/register/")
    app = gr.mount_gradio_app(app, gr_reset_pw, "/reset_pw/")
    return app