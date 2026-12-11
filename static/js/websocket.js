
const messageList = document.getElementById("message-list");
const messageInput = document.getElementById("message-input");
const composer = document.getElementById("composer");
const connectionStatus = document.getElementById("connection-status");


if (messageList) {

    const conversationId = messageList.dataset.conversationId;
    const currentUserId = messageList.dataset.userId;

    const protocol = window.location.protocol === "https:"
        ? "wss:"
        : "ws:";

    const socket = new WebSocket(
        `${protocol}//${window.location.host}/ws/chat/${conversationId}/`
    );

    const displayedMessages = new Set(
        Array.from(
            messageList.querySelectorAll("[data-message-id]")
        ).map(element => element.dataset.messageId)
    );

    const sendButton = composer?.querySelector(
        'button[type="submit"]'
    );

    let pending = null;
    let pendingTimer = null;


    function scrollToBottom() {

        messageList.scrollTop = messageList.scrollHeight;

    }


    function setStatus(text, state) {

        if (!connectionStatus) return;

        connectionStatus.textContent = text;
        connectionStatus.dataset.state = state;

    }


    function appendMessage(message) {

        if (displayedMessages.has(message.id)) {
            return;
        }

        displayedMessages.add(message.id);

        const isOutgoing = (
            message.sender_id === currentUserId
        );

        messageList.querySelector(".no-messages")?.remove();

        const row = document.createElement("div");

        row.className = isOutgoing
            ? "message-row outgoing"
            : "message-row incoming";

        row.dataset.messageId = message.id;
        row.dataset.sequence = message.sequence;


        const bubble = document.createElement("div");
        bubble.className = "message-bubble";


        if (!isOutgoing) {

            const sender = document.createElement("div");

            sender.className = "message-sender";
            sender.textContent = message.sender_name;

            bubble.appendChild(sender);

        }


        const body = document.createElement("div");

        body.className = "message-body";
        body.dir = "auto";
        body.textContent = message.body;


        const time = document.createElement("div");

        time.className = "message-time";
        time.textContent = message.time;


        bubble.appendChild(body);
        bubble.appendChild(time);

        row.appendChild(bubble);


        const nextMessage = Array.from(
            messageList.querySelectorAll("[data-sequence]")
        ).find(element =>
            Number(element.dataset.sequence) >
            Number(message.sequence)
        );

        messageList.insertBefore(
            row,
            nextMessage || null
        );

        scrollToBottom();

    }


    function clearPending() {

        clearTimeout(pendingTimer);

        pending = null;

        if (sendButton) {
            sendButton.disabled = false;
        }

    }


    socket.onopen = function () {

        setStatus("متصل", "connected");

    };


    socket.onclose = function () {

        if (pending) {

            setStatus(
                "وضعیت ارسال نامشخص؛ صفحه را بازخوانی کنید.",
                "disconnected"
            );

        } else {

            setStatus(
                "قطع اتصال؛ ارسال از طریق HTTP",
                "disconnected"
            );

        }

    };


    socket.onerror = function () {

        setStatus("خطای ارتباط", "disconnected");

    };


    socket.onmessage = function (event) {

        const data = JSON.parse(event.data);

        switch (data.event) {

            case "connection.ready":

                setStatus("متصل", "connected");

                break;


            case "message.new":

                appendMessage(data.message);

                break;


            case "message.ack":

                appendMessage(data.message);

                if (
                    pending &&
                    pending.id === data.message.client_message_id
                ) {

                    if (messageInput.value === pending.original) {
                        messageInput.value = "";
                    }

                    clearPending();

                    setStatus("متصل", "connected");

                    messageInput.focus();

                }

                break;


            case "error":

                clearPending();

                setStatus(data.message, "disconnected");

                break;

        }

    };


    if (composer && messageInput) {

        composer.addEventListener("submit", function (event) {

            if (pending) {

                event.preventDefault();
                return;

            }

            // HTTP fallback

            if (socket.readyState !== WebSocket.OPEN) {
                return;
            }

            event.preventDefault();

            const body = messageInput.value.trim();

            if (!body || body.length > 8000) {
                return;
            }

            const clientMessageId = crypto.randomUUID();

            pending = {
                id: clientMessageId,
                original: messageInput.value
            };

            if (sendButton) {
                sendButton.disabled = true;
            }

            try {

                socket.send(JSON.stringify({
                    event: "message.send",
                    body: body,
                    client_message_id: clientMessageId
                }));

            } catch {

                clearPending();

                setStatus("خطا در ارسال پیام", "disconnected");

                return;

            }

            pendingTimer = setTimeout(function () {

                if (pending) {

                    setStatus(
                        "پاسخ سرور دریافت نشد؛ صفحه را بازخوانی کنید.",
                        "disconnected"
                    );

                }

            }, 10000);

        });


        messageInput.addEventListener("keydown", function (event) {

            if (
                event.key === "Enter"
                && !event.shiftKey
                && !event.isComposing
            ) {

                event.preventDefault();

                if (messageInput.value.trim() && !pending) {
                    composer.requestSubmit();
                }

            }

        });

    }


    scrollToBottom();

}


// Copy group invitation

const copyInvite = document.getElementById("copy-invite");

if (copyInvite) {

    copyInvite.addEventListener("click", async function () {

        const input = document.getElementById("invite-link");

        try {

            await navigator.clipboard.writeText(input.value);

            this.textContent = "کپی شد";

        } catch {

            input.select();

            this.textContent = "Ctrl + C";

        }

    });

}
