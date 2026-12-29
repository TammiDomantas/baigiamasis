import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import {
  statusLabels,
  priorityLabels,
  classificationLabels,
  formatDate,
} from '../utils/ticketLabels'
import { Link } from 'react-router-dom'
import TicketFilters from '../components/TicketFilters'

export default function TicketListPage({
  user,
  manualReview = false,
}) {
  const [tickets, setTickets] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filters, setFilters] = useState({})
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
    const params = new URLSearchParams(filters)
    if (manualReview) {
      params.set('classification_status', 'manual_review')
    }

    const query = params.toString()
    const path = query ? `/tickets?${query}` : '/tickets'

    apiRequest(path, { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setTickets(data)
        }
      })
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
  }, [manualReview, filters])

  function handleApplyFilters(activeFilters) {
    setError('')
    setLoading(true)
    setFilters(activeFilters)
  }
  return (
    <section>
      <h1>{title}</h1>

      {!isEmployee && (
        <TicketFilters
          manualReview={manualReview}
          onApply={handleApplyFilters}
        />
      )}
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
                {!isEmployee && (
                  <>
                    <th>Grupė</th>
                    <th>Specialistas</th>
                  </>
                )}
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
                  
                  {!isEmployee && (
                    <>
                      <td>{ticket.assigned_group_name || '—'}</td>
                      <td>{ticket.assigned_specialist_name || '—'}</td>
                    </>
                  )}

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