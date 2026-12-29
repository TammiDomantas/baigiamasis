import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { formatDate } from '../utils/ticketLabels'

export default function TicketMessages({ ticket, user }) {
    const [messages, setMessages] = useState([])
    const [messageText, setMessageText] = useState('')
    const [loading, setLoading] = useState(true)
    const [sending, setSending] = useState(false)
    const [error, setError] = useState('')
    const [refreshCount, setRefreshCount] = useState(0)

    const canSend =
        ['user', 'specialist'].includes(user.role) &&
        ticket.status !== 'closed'

    useEffect(() => {
        const controller = new AbortController()

        apiRequest(`/tickets/${ticket.id}/messages`, {
            signal: controller.signal,
        })
            .then(setMessages)
            .catch((err) => {
                if (!controller.signal.aborted) {
                    setError(err.message)
                }
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoading(false)
                }
            })

        return () => controller.abort()
    }, [ticket.id, refreshCount])

    function refreshMessages() {
        setError('')
        setLoading(true)
        setRefreshCount((previous) => previous + 1)
    }

    async function handleSubmit(event) {
        event.preventDefault()
        const text = messageText.trim()
        if (!text) return

        setError('')
        setSending(true)

        try {
            const message = await apiRequest(
                `/tickets/${ticket.id}/messages`,
                {
                    method: 'POST',
                    body: {
                        message_text: text,
                    },
                }
            )

            setMessages((previous) => [...previous, message])
            setMessageText('')
        } catch (err) {
            setError(err.message)
        } finally {
            setSending(false)
        }
    }

    return (
        <div className="detail-card">
            <div className="section-header">
                <h2>Susirašinėjimas</h2>

                <button
                    className="secondary-button"
                    onClick={refreshMessages}
                    disabled={loading || sending}
                >
                    Atnaujinti
                </button>
            </div>

            {loading && <p>Kraunami pranešimai...</p>}

            {!loading && !error && messages.length === 0 && (
                <p>Pranešimų dar nėra.</p>
            )}

            <div className="messages">
                {messages.map((message) => (
                    <article
                        key={message.message_id}
                        className={
                            message.sender_id === user.user_id
                                ? 'message own-message'
                                : 'message'
                        }
                    >
                        <div className="message-header">
                            <strong>{message.sender_name}</strong>

                            <span>{formatDate(message.created_at)}</span>
                        </div>

                        <p>{message.message_text}</p>
                    </article>
                ))}
            </div>

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}

            {canSend && (
                <form
                    className="message-form"
                    onSubmit={handleSubmit}
                >
                    <div className="form-group">
                        <label htmlFor="message">Naujas pranešimas</label>

                        <textarea
                            id="message"
                            value={messageText}
                            onChange={(e) => setMessageText(e.target.value)}
                            rows={3}
                            required
                        />
                    </div>

                    <button
                        type="submit"
                        disabled={
                            loading || sending || !messageText.trim()
                        }
                    >
                        {sending ? 'Siunčiama...' : 'Siųsti'}
                    </button>
                </form>
            )}

            {ticket.status === 'closed' && (
                <p className="muted-text">
                    Užklausa uždaryta. Naujų pranešimų siųsti negalima.
                </p>
            )}
        </div>
    )
}