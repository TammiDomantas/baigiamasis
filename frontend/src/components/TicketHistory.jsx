import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import {
    statusLabels,
    priorityLabels,
    classificationLabels,
    methodLabels,
    levelLabels,
    formatDate,
} from '../utils/ticketLabels'

const historyLabels = {
    status: 'Būsena',
    category: 'Kategorija',
    priority: 'Prioritetas',
    group: 'Specialistų grupė',
    assigned_specialist: 'Atsakingo specialisto ID',
    impact: 'Poveikis',
    urgency: 'Skubumas',
    classification_status: 'Klasifikavimo būsena',
    classification_method: 'Klasifikavimo metodas',
}

const valueLabels = {
    status: statusLabels,
    priority: priorityLabels,
    impact: levelLabels,
    urgency: levelLabels,
    classification_status: classificationLabels,
    classification_method: methodLabels,
}

function formatHistoryValue(type, value) {
    if (value === null || value === undefined) {
        return '—'
    }

    return valueLabels[type]?.[value] ?? value
}

export default function TicketHistory({ ticketId }) {
    const [history, setHistory] = useState([])
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState('')

    useEffect(() => {
        const controller = new AbortController()
        apiRequest(`/tickets/${ticketId}/history`, {
            signal: controller.signal,
        })
            .then(setHistory)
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
    }, [ticketId])

    return (
        <div className="detail-card">
            <h2>Užklausos istorija</h2>

            {loading && <p>Kraunama istorija...</p>}

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}

            {!loading && !error && history.length === 0 && (
                <p>Istorijos įrašų nėra.</p>
            )}

            {!loading && !error && history.length > 0 && (
                <div className="table-container">
                    <table className="ticket-table">
                        <thead>
                            <tr>
                                <th>Data</th>
                                <th>Pakeitimas</th>
                                <th>Ankstesnė reikšmė</th>
                                <th>Nauja reikšmė</th>
                                <th>Atliko</th>
                                <th>Šaltinis</th>
                            </tr>
                        </thead>

                        <tbody>
                            {history.map((entry) => (
                                <tr key={entry.history_id}>
                                    <td>{formatDate(entry.changed_at)}</td>

                                    <td>
                                        {historyLabels[entry.change_type] ||
                                            entry.change_type}
                                    </td>

                                    <td>
                                        {formatHistoryValue(
                                            entry.change_type,
                                            entry.old_value
                                        )}
                                    </td>

                                    <td>
                                        {formatHistoryValue(
                                            entry.change_type,
                                            entry.new_value
                                        )}
                                    </td>

                                    <td>
                                        {entry.changed_by_name || '—'}
                                    </td>

                                    <td>
                                        {entry.change_source === 'system'
                                            ? 'Sistema'
                                            : 'Naudotojas'}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </div>
    )
}