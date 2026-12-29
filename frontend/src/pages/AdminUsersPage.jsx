import { useEffect, useState } from 'react'
import { apiRequest } from '../api'

const roleLabels = {
    user: 'Darbuotojas',
    specialist: 'Specialistas',
    admin: 'Administratorius',
}

function UserForm({ account, roles, user, onSaved, onCancel }) {
    const isEditing = account !== null
    const isSelf = account?.user_id === user.user_id

    const [form, setForm] = useState({
        full_name: account?.full_name ?? '',
        email: account?.email ?? '',
        password: '',
        role_id: String(account?.role_id ?? ''),
        is_active: String(account?.is_active ?? true),
    })

    const [saving, setSaving] = useState(false)
    const [error, setError] = useState('')

    function handleChange(event) {
        const { name, value } = event.target

        setForm((previous) => ({
            ...previous,
            [name]: value,
        }))
    }

    async function handleSubmit(event) {
        event.preventDefault()

        setError('')

        const selectedRole = roles.find(
            (role) => role.role_id === Number(form.role_id)
        )

        if (
            account?.role === 'specialist' &&
            selectedRole?.role_name !== 'specialist' &&
            !window.confirm(
                'Pakeitus specialisto rolę, jis bus pašalintas iš specialistų grupių. Ar tęsti?'
            )
        ) {
            return
        }

        setSaving(true)

        try {
            let savedAccount

            if (isEditing) {
                const body = {
                    full_name: form.full_name.trim(),
                }

                // prevent administrators from removing their own access
                if (!isSelf) {
                    body.role_id = Number(form.role_id)
                    body.is_active = form.is_active === 'true'
                }

                savedAccount = await apiRequest(
                    `/admin/users/${account.user_id}`,
                    {
                        method: 'PATCH',
                        body,
                    }
                )
            } else {
                savedAccount = await apiRequest('/admin/users', {
                    method: 'POST',
                    body: {
                        full_name: form.full_name.trim(),
                        email: form.email.trim().toLowerCase(),
                        password: form.password,
                        role_id: Number(form.role_id),
                    },
                })
            }

            onSaved(savedAccount)
        } catch (err) {
            const messages = {
                'Email already registered':
                    'Šis el. pašto adresas jau naudojamas.',
                'Specialist still has unfinished assigned tickets':
                    'Specialistas turi nebaigtų priskirtų užklausų.',
                'Cannot remove your own administrator access':
                    'Negalite panaikinti savo administratoriaus teisių.',
                'Full name cannot be empty':
                    'Vardas ir pavardė negali būti tušti.',
            }

            setError(messages[err.message] || err.message)
        } finally {
            setSaving(false)
        }
    }

    return (
        <form className="form-card" onSubmit={handleSubmit}>
            <div className="form-group">
                <label htmlFor="full_name">Vardas ir pavardė</label>

                <input
                    id="full_name"
                    name="full_name"
                    value={form.full_name}
                    onChange={handleChange}
                    maxLength={255}
                    required
                />
            </div>

            <div className="form-group">
                <label htmlFor="email">El. paštas</label>

                <input
                    id="email"
                    name="email"
                    type="email"
                    value={form.email}
                    onChange={handleChange}
                    maxLength={255}
                    disabled={isEditing}
                    required
                />
            </div>

            {!isEditing && (
                <div className="form-group">
                    <label htmlFor="password">Slaptažodis</label>

                    <input
                        id="password"
                        name="password"
                        type="password"
                        autoComplete="new-password"
                        value={form.password}
                        onChange={handleChange}
                        minLength={8}
                        maxLength={128}
                        required
                    />
                </div>
            )}

            <div className="form-group">
                <label htmlFor="role_id">Rolė</label>

                <select
                    id="role_id"
                    name="role_id"
                    value={form.role_id}
                    onChange={handleChange}
                    disabled={isSelf}
                    required
                >
                    <option value="">Pasirinkite rolę</option>

                    {roles.map((role) => (
                        <option key={role.role_id} value={role.role_id}>
                            {roleLabels[role.role_name]}
                        </option>
                    ))}
                </select>
            </div>

            {isEditing && (
                <div className="form-group">
                    <label htmlFor="is_active">Paskyros būsena</label>

                    <select
                        id="is_active"
                        name="is_active"
                        value={form.is_active}
                        onChange={handleChange}
                        disabled={isSelf}
                    >
                        <option value="true">Aktyvi</option>
                        <option value="false">Neaktyvi</option>
                    </select>
                </div>
            )}

            {isSelf && (
                <p className="muted-text">
                    Negalite pakeisti savo rolės arba deaktyvuoti savo paskyros.
                </p>
            )}

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}

            <div className="form-actions">
                <button
                    type="button"
                    className="secondary-button"
                    onClick={onCancel}
                    disabled={saving}
                >
                    Atšaukti
                </button>

                <button type="submit" disabled={saving}>
                    {saving
                        ? 'Išsaugoma...'
                        : isEditing
                            ? 'Išsaugoti pakeitimus'
                            : 'Sukurti naudotoją'}
                </button>
            </div>
        </form>
    )
}

export default function AdminUsersPage({ user, onProfileChange }) {
    const [accounts, setAccounts] = useState([])
    const [roles, setRoles] = useState([])
    const [editor, setEditor] = useState(null)
    const [loading, setLoading] = useState(true)
    const [error, setError] = useState('')

    useEffect(() => {
        const controller = new AbortController()

        const config = {
            signal: controller.signal,
        }

        Promise.all([
            apiRequest('/admin/users', config),
            apiRequest('/admin/roles', config),
        ])
            .then(([users, availableRoles]) => {
                if (!controller.signal.aborted) {
                    setAccounts(users)
                    setRoles(availableRoles)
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
    }, [])

    function handleSaved(savedAccount) {
        setAccounts((previous) => [
            ...previous.filter(
                (account) => account.user_id !== savedAccount.user_id
            ),
            savedAccount,
        ].sort((a, b) => a.full_name.localeCompare(b.full_name, 'lt')))

        if (savedAccount.user_id === user.user_id) {
            onProfileChange(savedAccount)
        }

        setEditor(null)
    }

    if (editor) {
        return (
            <section>
                <h1>
                    {editor.account
                        ? 'Naudotojo redagavimas'
                        : 'Naujas naudotojas'}
                </h1>

                <UserForm
                    key={editor.account?.user_id ?? 'new'}
                    account={editor.account}
                    roles={roles}
                    user={user}
                    onSaved={handleSaved}
                    onCancel={() => setEditor(null)}
                />
            </section>
        )
    }

    return (
        <section>
            <div className="section-header">
                <h1>Naudotojų valdymas</h1>

                <button
                    onClick={() => setEditor({ account: null })}
                    disabled={loading || Boolean(error)}
                >
                    Naujas naudotojas
                </button>
            </div>

            {loading && <p>Kraunami naudotojai...</p>}

            {error && (
                <p className="error-message" role="alert">
                    {error}
                </p>
            )}

            {!loading && !error && (
                <div className="table-container">
                    <table className="ticket-table">
                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>Vardas ir pavardė</th>
                                <th>El. paštas</th>
                                <th>Rolė</th>
                                <th>Būsena</th>
                                <th>Veiksmai</th>
                            </tr>
                        </thead>

                        <tbody>
                            {accounts.map((account) => (
                                <tr key={account.user_id}>
                                    <td>{account.user_id}</td>
                                    <td>{account.full_name}</td>
                                    <td>{account.email}</td>
                                    <td>{roleLabels[account.role]}</td>

                                    <td>
                                        <span
                                            className={
                                                account.is_active
                                                    ? 'account-status active'
                                                    : 'account-status inactive'
                                            }
                                        >
                                            {account.is_active
                                                ? 'Aktyvi'
                                                : 'Neaktyvi'}
                                        </span>
                                    </td>

                                    <td>
                                        <button
                                            className="small-button"
                                            onClick={() => setEditor({ account })}
                                        >
                                            Redaguoti
                                        </button>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
            )}
        </section>
    )
}