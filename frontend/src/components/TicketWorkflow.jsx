import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { useNavigate } from 'react-router-dom'
import TicketProcessing from './TicketProcessing'


export default function TicketWorkflow({ ticket, user, onUpdate }) {
    const canManage = ['specialist', 'admin'].includes(user.role)
    const navigate = useNavigate()
    const canProcess =
        canManage &&
        !['solved', 'closed'].includes(ticket.status) &&
        (
            ticket.classification_status === 'completed' ||
            (
                user.role === 'admin' &&
                ticket.classification_status === 'manual_review'
            )
        )

    const canAssign =
        canManage &&
        ticket.classification_status === 'completed' &&
        ticket.category_id != null &&
        ticket.priority_id != null &&
        ticket.assigned_group_id != null &&
        ['new', 'assigned', 'in_progress'].includes(ticket.status)

    const isAssignedSpecialist =
        user.role === 'specialist' &&
        ticket.assigned_specialist_id === user.user_id

    const isRequester =
        user.role === 'user' &&
        ticket.created_by === user.user_id

    const [specialists, setSpecialists] = useState([])

    const [specialistId, setSpecialistId] = useState(
        String(ticket.assigned_specialist_id ?? '')
    )

    const [loadingSpecialists, setLoadingSpecialists] =
        useState(canAssign)

    const [busy, setBusy] = useState(false)
    const [error, setError] = useState('')
    const [specialistError, setSpecialistError] = useState('')

    // retrieve specialists eligible for ticket assignment
    useEffect(() => {
        if (!canAssign) return

        const controller = new AbortController()

        apiRequest(`/tickets/${ticket.id}/specialists`, {
            signal: controller.signal,
        })
            .then(setSpecialists)
            .catch((err) => {
                if (!controller.signal.aborted) {
                    setSpecialistError(err.message)
                }
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoadingSpecialists(false)
                }
            })

        return () => controller.abort()
    }, [ticket.id, canAssign, ticket.assigned_group_id])

    // determine available status changes
    const actions = []

    if (isAssignedSpecialist && ticket.status === 'assigned') {
        actions.push({
            status: 'in_progress',
            label: 'Pradėti nagrinėti',
        })
    }

    if (isAssignedSpecialist && ticket.status === 'in_progress') {
        actions.push({
            status: 'solved',
            label: 'Pažymėti kaip išspręstą',
        })
    }

    if (ticket.status === 'solved' && (isRequester || user.role === 'admin')) {
        actions.push({
            status: 'closed',
            label: 'Uždaryti užklausą',
        })

        if (ticket.assigned_specialist_id && ticket.assigned_group_id) {
            actions.push({
                status: 'in_progress',
                label: 'Grąžinti nagrinėti',
            })
        }
    }

    async function updateTicket(endpoint, body) {
        setBusy(true)
        setError('')

        try {
            const updatedTicket = await apiRequest(
                `/tickets/${ticket.id}/${endpoint}`,
                {
                    method: 'PATCH',
                    body,
                }
            )

            // category change can remove specialist access to a ticket
            if (
                user.role === 'specialist' &&
                updatedTicket.assigned_group_id !== ticket.assigned_group_id
            ) {
                navigate('/tickets', { replace: true })
                return
            }
            onUpdate(updatedTicket)

        } catch (err) {
            setError(err.message)
        } finally {
            setBusy(false)
        }
    }

    function handleAssignment(event) {
        event.preventDefault()

        if (!specialistId) return

        updateTicket('assignment', {
            specialist_id: Number(specialistId),
        })
    }

    function handleStatusChange(status) {
        if (
            status === 'closed' &&
            !window.confirm(
                'Uždarytos užklausos pakartotinai atidaryti negalima. Ar tikrai norite ją uždaryti?'
            )
        ) {
            return
        }

        updateTicket('status', { status })
    }

    if (!canAssign && !canProcess && actions.length === 0) {
        return null
    }

    return (
        <div className="detail-card">
            <h2>Užklausos valdymas</h2>

            {canProcess && (
                <TicketProcessing
                    ticket={ticket}
                    user={user}
                    busy={busy}
                    onUpdateField={updateTicket}
                />
            )}
            {canAssign && (
                <form onSubmit={handleAssignment}>
                    <div className="form-group">
                        <label htmlFor="specialist">
                            Atsakingas specialistas
                        </label>

                        <select
                            id="specialist"
                            value={specialistId}
                            onChange={(e) => setSpecialistId(e.target.value)}
                            disabled={loadingSpecialists || busy}
                            required
                        >
                            <option value="">
                                Pasirinkite specialistą
                            </option>

                            {specialists.map((specialist) => (
                                <option
                                    key={specialist.user_id}
                                    value={specialist.user_id}
                                >
                                    {specialist.full_name}
                                </option>
                            ))}
                        </select>
                    </div>

                    {loadingSpecialists && (
                        <p>Kraunami specialistai...</p>
                    )}

                    {!loadingSpecialists && specialists.length === 0 && !specialistError && (
                        <p>Grupėje nėra tinkamų specialistų.</p>
                    )}

                    {specialistError && (
                        <p className="error-message">
                            {specialistError}
                        </p>
                    )}

                    <button
                        type="submit"
                        disabled={
                            busy ||
                            loadingSpecialists ||
                            !specialistId ||
                            Number(specialistId) === ticket.assigned_specialist_id
                        }
                    >
                        Priskirti specialistą
                    </button>
                </form>
            )}

            {actions.length > 0 && (
                <div className="workflow-actions">
                    {actions.map((action) => (
                        <button
                            key={action.status}
                            disabled={busy}
                            onClick={() => handleStatusChange(action.status)}
                        >
                            {action.label}
                        </button>
                    ))}
                </div>
            )}

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}
        </div>
    )
}