(async () => {
    const warning_template = `
<div v-if="message?.length > 0" class="modal-container">
    <div class="warning-modal modal">
        <div class="modal-title">訊息</div>
        <div class="modal-content">{{message}}</div>
        <div class="modal-footer">
            <button ref="btn_ref" class="btn sub-btn" @click="closeModal">關閉</button>
        </div>
    </div>
</div>`;

const success_template = `
<div v-if="message?.length > 0" class="modal-container success-modal-container">
    <div class="success-modal modal">
        <div class="modal-title">成功</div>
        <div class="modal-content">{{message}}</div>
        <div class="modal-footer">
            <button ref="btn_ref" class="btn sub-btn" @click="closeModal">關閉</button>
        </div>
    </div>
</div>`;
    let curr_id = 0;
window.showModal = (message, type = 'success', closedCallback = null) => {
    const id = ++curr_id;
    const app_node = document.createElement("div");
    const app_id = "app" + id;
    app_node.setAttribute("id", app_id);
    document.body.appendChild(app_node);
    const app = Vue.createApp({
        template: type === 'success' ? success_template : warning_template,
        setup: () => {
            const btn_ref = Vue.ref(null);
            const _message = Vue.ref(message);
            const closeModal = () => {
                app.unmount();
                document.body.removeChild(app_node);
                closedCallback?.();
            };
            Vue.onMounted(() => {
                btn_ref.value.focus();
            });
            return {
                btn_ref,
                closeModal,
                message: _message,
            };
        },
    });
    app.mount('#' + app_id);
};
})();

