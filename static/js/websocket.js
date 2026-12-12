
const messageList = document.getElementById("message-list");
const messageInput = document.getElementById("message-input");
const composer = document.getElementById("composer");
const connectionStatus = document.getElementById("connection-status");


if (messageList) {

    const conversationId = messageList.dataset.conversationId;
    const currentUserId = messageList.dataset.userId;

    const sendButton = composer?.querySelector(
        'button[type="submit"]'
    );

    const storageKey = `pending:${currentUserId}:${conversationId}`;

    let socket = null;
    let reconnectTimer = null;
    let ackTimer = null;
    let reconnectDelay = 1000;
    let ready = false;
    let stopped = false;
    let syncPromise = null;
    let sentId = null;
    let pending = null;

    try {
        pending = JSON.parse(
            sessionStorage.getItem(storageKey) || "null"
        );
    } catch {
        pending = null;
    }

    const displayedMessages = new Set(
        Array.from(
            messageList.querySelectorAll("[data-message-id]")
        ).map(element => element.dataset.messageId)
    );

    let syncCursor = Math.max(
        0,
        ...Array.from(
            messageList.querySelectorAll("[data-sequence]")
        ).map(element => Number(element.dataset.sequence))
         .filter(Number.isFinite)
    );


    // Connection status

    function setStatus(text, state) {

        if (!connectionStatus) return;

        connectionStatus.textContent = text;
        connectionStatus.dataset.state = state;

    }


    function scrollToBottom() {

        messageList.scrollTop = messageList.scrollHeight;

    }


    // Pending message storage

    function savePending() {

        try {

            if (pending) {

                sessionStorage.setItem(
                    storageKey,
                    JSON.stringify(pending)
                );

            } else {

                sessionStorage.removeItem(storageKey);

            }

        } catch {
            // In-memory fallback
        }

        if (sendButton) {
            sendButton.disabled = Boolean(pending);
        }

    }


    function clearPending() {

        clearTimeout(ackTimer);

        pending = null;
        sentId = null;

        savePending();

    }


    // Render messages

    function appendMessage(message) {

        if (displayedMessages.has(message.id)) {
            return;
        }

        displayedMessages.add(message.id);

        const outgoing = message.sender_id === currentUserId;

        messageList.querySelector(".no-messages")?.remove();

        const row = document.createElement("div");

        row.className = outgoing
            ? "message-row outgoing"
            : "message-row incoming";

        row.dataset.messageId = message.id;
        row.dataset.sequence = message.sequence;


        const bubble = document.createElement("div");
        bubble.className = "message-bubble";


        if (!outgoing) {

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


    function processMessage(message) {

        appendMessage(message);

        if (
            pending &&
            message.sender_id === currentUserId &&
            message.client_message_id === pending.id
        ) {

            clearPending();

            setStatus("متصل", "connected");

        }

    }


    // Recover missed messages

    async function recoverMessages() {

        if (syncPromise) {
            return syncPromise;
        }

        syncPromise = (async () => {

            let hasMore = true;

            while (hasMore && !stopped) {

                const response = await fetch(
                    `/conversation/${conversationId}/sync/?after=${syncCursor}`,
                    {
                        credentials: "same-origin",
                        cache: "no-store",
                        signal: AbortSignal.timeout(10000)
                    }
                );

                if (
                    response.redirected ||
                    [401, 403, 404].includes(response.status)
                ) {

                    stopped = true;

                    setStatus(
                        "دسترسی به گفتگو برقرار نیست",
                        "disconnected"
                    );

                    socket?.close();

                    return;

                }

                if (!response.ok) {
                    throw new Error("Sync failed");
                }

                const data = await response.json();

                for (const message of data.messages) {
                    processMessage(message);
                }

                syncCursor = data.next_after;
                hasMore = data.has_more;

            }

        })();

        try {

            await syncPromise;

        } finally {

            syncPromise = null;

        }

    }


    // Send pending message

    function sendPending() {

        if (
            !pending ||
            !ready ||
            !socket ||
            socket.readyState !== WebSocket.OPEN ||
            sentId === pending.id
        ) {
            return;
        }

        try {

            socket.send(JSON.stringify({
                event: "message.send",
                body: pending.body,
                client_message_id: pending.id
            }));

            sentId = pending.id;

            setStatus("در حال ارسال...", "connecting");

            clearTimeout(ackTimer);

            ackTimer = setTimeout(() => {

                if (pending) {
                    socket?.close();
                }

            }, 10000);

        } catch {

            socket?.close();

        }

    }


    // Automatic reconnection

    function scheduleReconnect() {

        if (stopped) return;

        clearTimeout(reconnectTimer);

        if (!navigator.onLine) {

            setStatus("اینترنت قطع است", "disconnected");

            return;

        }

        setStatus(
            "در انتظار اتصال مجدد...",
            "connecting"
        );

        reconnectTimer = setTimeout(() => {

            connect();

        }, reconnectDelay);

        reconnectDelay = Math.min(
            reconnectDelay * 2,
            30000
        );

    }


    function connect() {

        if (stopped || !navigator.onLine) return;

        if (
            socket &&
            (
                socket.readyState === WebSocket.OPEN ||
                socket.readyState === WebSocket.CONNECTING ||
                socket.readyState === WebSocket.CLOSING
            )
        ) {
            return;
        }

        clearTimeout(reconnectTimer);

        const protocol = window.location.protocol === "https:"
            ? "wss:"
            : "ws:";

        const ws = new WebSocket(
            `${protocol}//${window.location.host}/ws/chat/${conversationId}/`
        );

        socket = ws;

        ready = false;
        sentId = null;

        setStatus("در حال اتصال...", "connecting");


        ws.onopen = () => {

            setStatus(
                "در حال همگام‌سازی...",
                "connecting"
            );

        };


        ws.onmessage = async (event) => {

            let data;

            try {
                data = JSON.parse(event.data);
            } catch {
                return;
            }

            switch (data.event) {

                case "connection.ready":

                    try {

                        await recoverMessages();

                        if (
                            stopped ||
                            socket !== ws ||
                            ws.readyState !== WebSocket.OPEN
                        ) {
                            return;
                        }

                        ready = true;
                        reconnectDelay = 1000;

                        setStatus("متصل", "connected");

                        sendPending();

                    } catch {

                        ws.close();

                    }

                    break;


                case "message.new":

                case "message.ack":

                    processMessage(data.message);

                    break;


                case "error":

                    if (
                        pending &&
                        String(data.message).includes("دیتابیس")
                    ) {

                        ws.close();

                        break;

                    }

                    if (pending && messageInput) {

                        if (!messageInput.value.trim()) {
                            messageInput.value = pending.body;
                        }

                    }

                    clearPending();

                    setStatus(
                        data.message || "خطا در ارسال",
                        "disconnected"
                    );

                    break;

            }

        };


        ws.onclose = (event) => {

            if (socket !== ws) return;

            ready = false;
            sentId = null;
            socket = null;

            clearTimeout(ackTimer);

            if (event.code === 4403) {

                stopped = true;

                setStatus(
                    "دسترسی به گفتگو لغو شده",
                    "disconnected"
                );

                return;

            }

            scheduleReconnect();

        };


        ws.onerror = () => {

            setStatus(
                "خطای ارتباط",
                "disconnected"
            );

        };

    }


    // Composer

    if (composer && messageInput) {

        composer.addEventListener("submit", (event) => {

            event.preventDefault();

            if (pending || stopped) return;

            const body = messageInput.value.trim();

            if (!body || body.length > 8000) {
                return;
            }

            if (!crypto.randomUUID) {

                setStatus(
                    "برای ارسال پیام از HTTPS یا localhost استفاده کنید.",
                    "disconnected"
                );

                return;

            }

            pending = {
                id: crypto.randomUUID(),
                body: body
            };

            savePending();

            messageInput.value = "";

            if (ready) {

                sendPending();

            } else {

                setStatus(
                    "پیام در انتظار اتصال",
                    "connecting"
                );

                connect();

            }

        });


        messageInput.addEventListener("keydown", (event) => {

            if (
                event.key === "Enter" &&
                !event.shiftKey &&
                !event.isComposing
            ) {

                event.preventDefault();

                if (messageInput.value.trim() && !pending) {
                    composer.requestSubmit();
                }

            }

        });

    }


    // Browser network events

    window.addEventListener("online", () => {

        reconnectDelay = 1000;

        connect();

    });


    window.addEventListener("offline", () => {

        clearTimeout(reconnectTimer);

        setStatus("اینترنت قطع است", "disconnected");

        socket?.close();

    });


    // Periodic synchronization

    setInterval(() => {

        if (ready && !stopped) {

            recoverMessages().catch(() => {
                socket?.close();
            });

        }

    }, 15000);


    savePending();

    scrollToBottom();

    connect();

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
