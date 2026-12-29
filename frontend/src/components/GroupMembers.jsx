import { useEffect, useState } from 'react'
import { apiRequest } from '../api'

export default function GroupMembers({ group }) {
    const [members, setMembers] = useState([])
    const [accounts, setAccounts] = useState([])
    const [selectedUser, setSelectedUser] = useState('')
    const [loading, setLoading] = useState(true)
    const [busy, setBusy] = useState(false)
    const [loadError, setLoadError] = useState('')
    const [error, setError] = useState('')

    const groupId = group.group_id

    useEffect(() => {
        const controller = new AbortController()

        const config = {
            signal: controller.signal,
        }

        Promise.all([
            apiRequest(`/admin/groups/${groupId}/members`, config),
            apiRequest('/admin/users', config),
        ])
            .then(([groupMembers, users]) => {
                if (!controller.signal.aborted) {
                    setMembers(groupMembers)
                    setAccounts(users)
                }
            })
            .catch((err) => {
                if (!controller.signal.aborted) {
                    setLoadError(err.message)
                }
            })
            .finally(() => {
                if (!controller.signal.aborted) {
                    setLoading(false)
                }
            })

        return () => controller.abort()
    }, [groupId])

    // only active specialists who are not already group members
    const availableSpecialists = accounts.filter(
        (account) =>
            account.role === 'specialist' &&
            account.is_active &&
            !members.some(
                (member) => member.user_id === account.user_id
            )
    )

    async function handleAdd(event) {
        event.preventDefault()

        if (!selectedUser) return

        setBusy(true)
        setError('')

        try {
            const member = await apiRequest(
                `/admin/groups/${groupId}/members`,
                {
                    method: 'POST',
                    body: {
                        user_id: Number(selectedUser),
                    },
                }
            )

            setMembers((previous) =>
                [...previous, member].sort(
                    (a, b) => a.full_name.localeCompare(b.full_name, 'lt')
                )
            )

            setSelectedUser('')
        } catch (err) {
            setError(err.message)
        } finally {
            setBusy(false)
        }
    }

    async function handleRemove(member) {
        if (!window.confirm(
            `Ar tikrai norite pašalinti „${member.full_name}“ iš šios grupės?`
        )) {
            return
        }

        setBusy(true)
        setError('')

        try {
            await apiRequest(
                `/admin/groups/${groupId}/members/${member.user_id}`,
                {
                    method: 'DELETE',
                }
            )

            setMembers((previous) =>
                previous.filter(
                    (item) => item.user_id !== member.user_id
                )
            )
        } catch (err) {
            setError(
                err.message === 'Specialist still has unfinished tickets in this group'
                    ? 'Specialistas turi nebaigtų užklausų šioje grupėje.'
                    : err.message
            )
        } finally {
            setBusy(false)
        }
    }

    if (loading) {
        return <p>Kraunami grupės nariai...</p>
    }

    if (loadError) {
        return <p className="error-message">{loadError}</p>
    }

    return (
        <div className="detail-card">
            <h2>Grupės nariai ({members.length})</h2>

            {members.length === 0 ? (
                <p>Grupėje nėra narių.</p>
            ) : (
                <div className="table-container">
                    <table className="ticket-table">
                        <thead>
                            <tr>
                                <th>Vardas ir pavardė</th>
                                <th>El. paštas</th>
                                <th>Paskyros būsena</th>
                                <th>Veiksmai</th>
                            </tr>
                        </thead>

                        <tbody>
                            {members.map((member) => (
                                <tr key={member.user_id}>
                                    <td>{member.full_name}</td>
                                    <td>{member.email}</td>
                                    <td>
                                        {member.is_active ? 'Aktyvi' : 'Neaktyvi'}
                                    </td>

                                    <td>
                                        <button
                                            className="small-button danger-button"
                                            disabled={busy}
                                            onClick={() => handleRemove(member)}
                                        >
                                            Pašalinti
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}

            {group.is_active ? (
                <form className="message-form" onSubmit={handleAdd}>
                    <div className="form-group">
                        <label htmlFor="new-member">
                            Pridėti specialistą
                        </label>

                        <select
                            id="new-member"
                            value={selectedUser}
                            onChange={(e) => setSelectedUser(e.target.value)}
                            disabled={busy}
                            required
                        >
                            <option value="">Pasirinkite specialistą</option>

                            {availableSpecialists.map((specialist) => (
                                <option
                                    key={specialist.user_id}
                                    value={specialist.user_id}
                                >
                                    {specialist.full_name} ({specialist.email})
                                </option>
                            ))}
                        </select>
                    </div>

                    {availableSpecialists.length === 0 && (
                        <p>Nėra specialistų, kuriuos galima pridėti.</p>
                    )}

                    <button type="submit" disabled={busy || !selectedUser}>
                        Pridėti prie grupės
                    </button>
                </form>
            ) : (
                <p className="muted-text">
                    Į neaktyvią grupę naujų narių pridėti negalima.
                </p>
            )}

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}
        </div>
    )
}