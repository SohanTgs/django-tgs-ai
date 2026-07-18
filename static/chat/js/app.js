(function ($) {
    "use strict";

    var config = window.TGS_CONFIG;
    var conversationId = config.conversationId || null;
    var sending = false;
    var followOutput = true;
    var scrollFrame = null;
    var userScrolling = false;
    var userScrollTimer = null;

    function csrfToken() {
        return $("[name=csrfmiddlewaretoken]").val();
    }

    function escapeHtml(value) {
        return $("<div>").text(value).html();
    }

    function formatContent(value) {
        return escapeHtml(value).replace(/\n/g, "<br>");
    }

    function markdownContent(value) {
        if (!window.marked || !window.DOMPurify) {
            return formatContent(value);
        }

        var rendered = window.marked.parse(String(value || ""), {
            breaks: true,
            gfm: true
        });
        return window.DOMPurify.sanitize(rendered, {
            USE_PROFILES: {html: true},
            ADD_ATTR: ["target", "rel"]
        });
    }

    function renderIcons() {
        if (window.lucide) {
            window.lucide.createIcons();
        }
    }

    function scrollToBottom(immediate) {
        var messages = document.getElementById("messages");
        if (!messages) return;

        if (scrollFrame) {
            window.cancelAnimationFrame(scrollFrame);
        }
        scrollFrame = window.requestAnimationFrame(function () {
            messages.scrollTo({
                top: messages.scrollHeight,
                behavior: immediate ? "auto" : "smooth"
            });
            window.requestAnimationFrame(function () {
                if (followOutput) {
                    messages.scrollTop = messages.scrollHeight;
                }
            });
        });
    }

    function languageName(code) {
        var match = (code.attr("class") || "").match(/(?:lang|language)-([\w-]+)/i);
        return match ? match[1].toUpperCase() : "CODE";
    }

    function decorateContent(element) {
        element.find("a").attr({target: "_blank", rel: "noopener noreferrer"});

        element.find("img").each(function () {
            var image = $(this);
            var imageElement = this;
            var settleImage = function () {
                if (followOutput) scrollToBottom(true);
            };
            image.attr({loading: "eager", decoding: "async"});
            image.one("load", settleImage);
            image.on("error", function () {
                image.addClass("image-load-error").attr("alt", image.attr("alt") || "Image could not be loaded");
            });
            if (imageElement.decode) {
                imageElement.decode().then(settleImage).catch(function () {});
            } else if (imageElement.complete) {
                settleImage();
            }
        });

        element.find("pre > code").each(function () {
            var code = $(this);
            var pre = code.parent();
            if (window.hljs) {
                window.hljs.highlightElement(this);
            }
            pre.wrap('<div class="code-block"></div>');
            pre.before(
                '<div class="code-toolbar">' +
                    '<span class="code-language">' + escapeHtml(languageName(code)) + "</span>" +
                    '<button class="code-copy" type="button" aria-label="Copy code" title="Copy code">' +
                        '<i data-lucide="copy"></i>' +
                    "</button>" +
                "</div>"
            );
        });
        renderIcons();
    }

    function renderMessage(element, content) {
        element.html(markdownContent(content));
        decorateContent(element);
        if (followOutput) scrollToBottom(true);
    }

    function appendMessage(role, content, isError) {
        $(".empty-state").remove();
        var isAssistant = role === "assistant";
        var article = $(
            '<article class="message message-' + role + (isError ? ' message-error' : '') + '">' +
                '<div class="message-avatar">' + (isAssistant ? "T" : "Y") + "</div>" +
                '<div class="message-body">' +
                    '<div class="message-label">' + (isAssistant ? "TGS" : "You") + "</div>" +
                    '<div class="message-content"></div>' +
                "</div>" +
            "</article>"
        );
        $("#messages").append(article);
        followOutput = true;
        renderMessage(article.find(".message-content"), content);
        scrollToBottom(true);
    }

    function showTyping() {
        $("#messages").append(
            '<article class="message message-assistant" id="typing-message">' +
                '<div class="message-avatar">T</div>' +
                '<div class="message-body"><div class="message-label">TGS</div>' +
                '<div class="message-content streaming-content">' +
                    '<div class="typing-dots"><span></span><span></span><span></span></div>' +
                "</div></div>" +
            "</article>"
        );
        followOutput = true;
        scrollToBottom(true);
    }

    function updateStreamingMessage(content) {
        var message = $("#typing-message .message-content");
        message.empty().text(content).append('<span class="stream-cursor" aria-hidden="true"></span>');
        if (followOutput) scrollToBottom(true);
    }

    function finishStreamingMessage(content, isError) {
        var article = $("#typing-message");
        if (!article.length) {
            appendMessage("assistant", content, isError);
            return;
        }
        article.removeAttr("id").toggleClass("message-error", Boolean(isError));
        var message = article.find(".message-content").removeClass("streaming-content");
        renderMessage(message, content);
    }

    function handleStreamEvent(streamEvent, state) {
        if (streamEvent.type === "meta") {
            conversationId = streamEvent.conversation_id;
            window.history.replaceState({}, "", "?c=" + conversationId);
            upsertConversation(conversationId, streamEvent.title);
        } else if (streamEvent.type === "token") {
            state.answer += streamEvent.content || "";
            updateStreamingMessage(state.answer);
        } else if (streamEvent.type === "done") {
            state.completed = true;
        } else if (streamEvent.type === "error") {
            throw new Error(streamEvent.message || "TGS could not complete that request.");
        }
    }

    async function processStreamLine(line, state) {
        if (!line.trim()) return;
        var streamEvent = JSON.parse(line);
        handleStreamEvent(streamEvent, state);
        if (streamEvent.type === "token") {
            await new Promise(function (resolve) {
                window.requestAnimationFrame(resolve);
            });
        }
    }

    async function requestStreamingReply(content) {
        var response = await window.fetch(config.sendUrl, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken()
            },
            body: JSON.stringify({message: content, conversation_id: conversationId})
        });

        if (!response.ok) {
            var failure = await response.json().catch(function () { return {}; });
            throw new Error(failure.error || "TGS could not complete that request.");
        }
        if (!response.body) {
            throw new Error("This browser does not support streaming responses.");
        }

        var reader = response.body.getReader();
        var decoder = new TextDecoder();
        var buffer = "";
        var state = {answer: "", completed: false};

        while (true) {
            var chunk = await reader.read();
            buffer += decoder.decode(chunk.value || new Uint8Array(), {stream: !chunk.done});
            var lines = buffer.split("\n");
            buffer = lines.pop();
            for (var index = 0; index < lines.length; index += 1) {
                await processStreamLine(lines[index], state);
            }
            if (chunk.done) break;
        }
        if (buffer.trim()) {
            await processStreamLine(buffer, state);
        }
        if (!state.completed) {
            throw new Error("The response stream ended before TGS finished.");
        }
        finishStreamingMessage(state.answer, false);
    }

    function updateComposer() {
        var hasText = $.trim($("#message-input").val()).length > 0;
        $("#send-button").prop("disabled", sending || !hasText);
    }

    function upsertConversation(id, title) {
        $(".no-conversations").remove();
        $(".conversation-item").removeClass("active");
        var existing = $('.conversation-item[data-id="' + id + '"]');
        if (existing.length) {
            existing.addClass("active").find("a span").text(title);
            return;
        }

        var item = $(
            '<div class="conversation-item active" data-id="' + id + '">' +
                '<a href="?c=' + id + '">' +
                    '<i data-lucide="message-square"></i>' +
                    "<span></span>" +
                "</a>" +
                '<button class="delete-chat icon-button" type="button" aria-label="Delete conversation" title="Delete conversation">' +
                    '<i data-lucide="trash-2"></i>' +
                "</button>" +
            "</div>"
        );
        item.find("span").text(title);
        $(".conversation-list").prepend(item);
        renderIcons();
    }

    function autoSize() {
        var input = this;
        input.style.height = "auto";
        input.style.height = Math.min(input.scrollHeight, 180) + "px";
    }

    function closeSidebar() {
        $("#sidebar, #sidebar-scrim").removeClass("open");
    }

    $("#message-input").on("input", function () {
        autoSize.call(this);
        updateComposer();
    }).on("keydown", function (event) {
        if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            $("#chat-form").trigger("submit");
        }
    });

    $("#chat-form").on("submit", function (event) {
        event.preventDefault();
        var input = $("#message-input");
        var content = $.trim(input.val());
        if (!content || sending) return;

        sending = true;
        appendMessage("user", content, false);
        input.val("").css("height", "auto");
        updateComposer();
        showTyping();

        requestStreamingReply(content).catch(function (error) {
            finishStreamingMessage(error.message || "TGS could not complete that request.", true);
        }).finally(function () {
            sending = false;
            updateComposer();
            input.trigger("focus");
        });
    });

    $("#new-chat").on("click", function () {
        $.ajax({
            url: config.createUrl,
            method: "POST",
            headers: {"X-CSRFToken": csrfToken()}
        }).done(function (response) {
            window.location.href = "?c=" + response.id;
        });
    });

    $(document).on("click", ".delete-chat", function (event) {
        event.preventDefault();
        event.stopPropagation();
        var item = $(this).closest(".conversation-item");
        var id = item.data("id");
        if (!window.confirm("Delete this conversation?")) return;

        $.ajax({
            url: config.deleteUrlTemplate.replace("00000000-0000-0000-0000-000000000000", id),
            method: "POST",
            headers: {"X-CSRFToken": csrfToken()}
        }).done(function () {
            if (String(conversationId) === String(id)) {
                window.location.href = "/";
            } else {
                item.remove();
            }
        });
    });

    $(document).on("click", ".code-copy", function () {
        var button = $(this);
        var code = button.closest(".code-block").find("pre code").text();
        var copy = navigator.clipboard && window.isSecureContext
            ? navigator.clipboard.writeText(code)
            : new Promise(function (resolve, reject) {
                var textarea = $("<textarea>").val(code).css({position: "fixed", opacity: 0}).appendTo("body");
                textarea[0].select();
                try {
                    document.execCommand("copy") ? resolve() : reject();
                } catch (error) {
                    reject(error);
                }
                textarea.remove();
            });

        copy.then(function () {
            button.attr({"aria-label": "Code copied", title: "Code copied"}).html('<i data-lucide="check"></i>');
            renderIcons();
            window.setTimeout(function () {
                button.attr({"aria-label": "Copy code", title: "Copy code"}).html('<i data-lucide="copy"></i>');
                renderIcons();
            }, 1600);
        });
    });

    $("#open-sidebar").on("click", function () {
        $("#sidebar, #sidebar-scrim").addClass("open");
    });
    $("#close-sidebar, #sidebar-scrim").on("click", closeSidebar);

    function markUserScrolling() {
        userScrolling = true;
        window.clearTimeout(userScrollTimer);
        userScrollTimer = window.setTimeout(function () {
            userScrolling = false;
        }, 350);
    }

    $("#messages").on("wheel touchstart pointerdown", markUserScrolling).on("scroll", function () {
        var messages = this;
        var nearBottom = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 80;
        if (nearBottom) {
            followOutput = true;
        } else if (userScrolling) {
            followOutput = false;
        }
    });

    $(".message-content").each(function () {
        var element = $(this);
        renderMessage(element, element.text());
    });

    if (window.ResizeObserver) {
        new ResizeObserver(function () {
            if (followOutput) scrollToBottom(true);
        }).observe(document.getElementById("messages"));
    }

    window.TGSChat = {
        appendMessage: appendMessage,
        renderMessage: function (element, content) {
            renderMessage($(element), content);
        },
        scrollToBottom: scrollToBottom
    };

    renderIcons();
    scrollToBottom(true);
    updateComposer();
})(window.jQuery);
