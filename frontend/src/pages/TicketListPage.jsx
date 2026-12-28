import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import {
  statusLabels,
  priorityLabels,
  classificationLabels,
  formatDate,
} from '../utils/ticketLabels'
import { Link } from 'react-router-dom'

export default function TicketListPage({
  user,
  manualReview = false,
}) {
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const isEmployee = user.role === 'user'

  const title = manualReview
    ? 'Rankinė peržiūra'
    : {
        user: 'Mano užklausos',
        specialist: 'Grupių užklausos',
        admin: 'Visos užklausos',
      }[user.role]

  useEffect(() => {
    const controller = new AbortController()

    const path = manualReview
      ? '/tickets?classification_status=manual_review'
      : '/tickets'

    apiRequest(path, { signal: controller.signal })
      .then(setTickets)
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
  }, [manualReview])

  return (
    <section>
      <h1>{title}</h1>

      {loading && <p>Kraunamos užklausos...</p>}

      {error && (
        <p className="error-message" role="alert">
          {error}
        </p>
      )}

      {!loading && !error && tickets.length === 0 && (
        <p>Užklausų nėra.</p>
      )}

      {!loading && !error && tickets.length > 0 && (
        <div className="table-container">
          <table className="ticket-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Tema</th>

                {!isEmployee && <th>Darbuotojas</th>}

                <th>Kategorija</th>
                <th>Prioritetas</th>
                <th>Būsena</th>

                {!isEmployee && <th>Klasifikavimas</th>}

                <th>Sukurta</th>
              </tr>
            </thead>

            <tbody>
              {tickets.map((ticket) => (
                <tr key={ticket.id}>
                  <td>#{ticket.id}</td>
                  <td>
                    <Link
                        className="ticket-link"
                        to={`/tickets/${ticket.id}`}
                    >
                        {ticket.title}
                    </Link>
                  </td>

                  {!isEmployee && (
                    <td>{ticket.requester_name}</td>
                  )}

                  <td>{ticket.category_name || '—'}</td>

                  <td>
                    <span className={`priority ${ticket.priority || ''}`}>
                      {priorityLabels[ticket.priority] || '—'}
                    </span>
                  </td>

                  <td>
                    <span className={`status ${ticket.status}`}>
                      {statusLabels[ticket.status] || ticket.status}
                    </span>
                  </td>

                  {!isEmployee && (
                    <td>
                      {classificationLabels[ticket.classification_status]}
                    </td>
                  )}

                  <td>{formatDate(ticket.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}