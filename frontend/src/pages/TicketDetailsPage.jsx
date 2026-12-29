import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { apiRequest } from '../api'
import TicketMessages from '../components/TicketMessages'
import TicketHistory from '../components/TicketHistory'
import TicketWorkflow from '../components/TicketWorkflow'

import {
  statusLabels,
  priorityLabels,
  classificationLabels,
  scopeLabels,
  continuityLabels,
  alternativeLabels,
  levelLabels,
  methodLabels,
  formatDate,
} from '../utils/ticketLabels'

function Detail({ label, value }) {
  return (
    <div className="detail-item">
      <dt>{label}</dt>
      <dd>{value ?? '—'}</dd>
    </div>
  )
}

export default function TicketDetailsPage({ user }) {
  const { ticketId } = useParams()

  return (
    <TicketDetails
      key={ticketId}
      ticketId={ticketId}
      user={user}
    />
  )
}

function TicketDetails({ ticketId, user }) {
  const [ticket, setTicket] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const canManage = ['specialist', 'admin'].includes(user.role)
  const [historyVersion, setHistoryVersion] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    apiRequest(`/tickets/${ticketId}`, {
      signal: controller.signal,
    })
      .then(setTicket)
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(
            err.status === 404
              ? 'Užklausa nerasta arba neturite prieigos.'
              : err.message
          )
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [ticketId])

  function handleTicketUpdate(updatedTicket) {
    setTicket(updatedTicket)
    setHistoryVersion((previous) => previous + 1)
  }

  if (loading) {
    return <p>Kraunama užklausa...</p>
  }

  if (error || !ticket) {
    return (
      <section>
        <Link to="/tickets">← Grįžti į užklausas</Link>
        <p className="error-message">
          {error || 'Užklausa nerasta.'}
        </p>
      </section>
    )
  }

  return (
    <section>
      <Link to="/tickets" className="back-link">
        ← Grįžti į užklausas
      </Link>

      <h1>#{ticket.id} — {ticket.title}</h1>

      <div className="detail-card">
        <h2>Problemos informacija</h2>

        <p className="ticket-description">
          {ticket.description}
        </p>

        <dl className="details-grid">
          <Detail label="Vieta" value={ticket.location} />
          <Detail
            label="Pateikė"
            value={ticket.requester_name}
          />
          <Detail
            label="Sukurta"
            value={formatDate(ticket.created_at)}
          />
          <Detail
            label="Atnaujinta"
            value={formatDate(ticket.updated_at)}
          />
        </dl>
      </div>

      <div className="detail-card">
        <h2>Užklausos informacija</h2>

        <dl className="details-grid">
          <Detail
            label="Būsena"
            value={statusLabels[ticket.status]}
          />

          <Detail
            label="Kategorija"
            value={ticket.category_name}
          />

          <Detail
            label="Prioritetas"
            value={priorityLabels[ticket.priority]}
          />

          <Detail
            label="Atsakinga grupė"
            value={ticket.assigned_group_name}
          />

          <Detail
            label="Atsakingas specialistas"
            value={ticket.assigned_specialist_name}
          />

          <Detail
            label="Klasifikavimo būsena"
            value={classificationLabels[ticket.classification_status]}
          />
        </dl>
      </div>

      <div className="detail-card">
        <h2>Problemos poveikis ir skubumas</h2>

        <dl className="details-grid">
          <Detail
            label="Paveikti darbuotojai"
            value={scopeLabels[ticket.affected_scope]}
          />

          <Detail
            label="Darbo tęstinumas"
            value={continuityLabels[ticket.work_continuity]}
          />

          <Detail
            label="Alternatyvios darbo priemonės"
            value={alternativeLabels[ticket.alternative_available]}
          />

          <Detail
            label="Pavojus saugai"
            value={ticket.safety_risk ? 'Taip' : 'Ne'}
          />

          <Detail
            label="Nustatytas poveikis"
            value={levelLabels[ticket.impact]}
          />

          <Detail
            label="Nustatytas skubumas"
            value={levelLabels[ticket.urgency]}
          />
        </dl>
      </div>

      {canManage && (
        <div className="detail-card">
          <h2>Automatinio apdorojimo rezultatai</h2>

          <dl className="details-grid">
            <Detail
              label="Prognozuota kategorija"
              value={ticket.predicted_category_name}
            />

            <Detail
              label="Klasifikavimo įvertis"
              value={ticket.classification_score?.toFixed(4)}
            />

            <Detail
              label="Pradinis prioritetas"
              value={priorityLabels[ticket.initial_priority_name]}
            />

            <Detail
              label="Klasifikavimo metodas"
              value={methodLabels[ticket.classification_method]}
            />
          </dl>
        </div>
      )}

      <TicketWorkflow
        key={`workflow-${historyVersion}`}
        ticket={ticket}
        user={user}
        onUpdate={handleTicketUpdate}
      />

      <TicketMessages
        ticket={ticket}
        user={user}
      />

      <TicketHistory
        key={`history-${historyVersion}`}
        ticketId={ticket.id}
      />
    </section>
  )
}