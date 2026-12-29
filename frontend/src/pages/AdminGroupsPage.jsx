import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import GroupMembers from '../components/GroupMembers'

function GroupForm({ group, onSaved, onCancel }) {
  const isEditing = group !== null

  const [form, setForm] = useState({
    group_name: group?.group_name ?? '',
    description: group?.description ?? '',
    is_active: String(group?.is_active ?? true),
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

    setSaving(true)
    setError('')

    try {
      const body = {
        group_name: form.group_name.trim(),
        description: form.description.trim() || null,
      }

      if (isEditing) {
        body.is_active = form.is_active === 'true'
      }

      const savedGroup = await apiRequest(
        isEditing
          ? `/admin/groups/${group.group_id}`
          : '/admin/groups',
        {
          method: isEditing ? 'PATCH' : 'POST',
          body,
        }
      )

      onSaved(savedGroup)
    } catch (err) {
      const messages = {
        'Specialist group already exists':
          'Specialistų grupė tokiu pavadinimu jau egzistuoja.',
        'Specialist group name already exists':
          'Specialistų grupė tokiu pavadinimu jau egzistuoja.',
        'Group has active categories':
          'Grupei vis dar priskirtos aktyvios kategorijos.',
        'Group still has unfinished tickets':
          'Grupė turi nebaigtų užklausų.',
      }

      setError(messages[err.message] || err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="group_name">Grupės pavadinimas</label>

        <input
          id="group_name"
          name="group_name"
          value={form.group_name}
          onChange={handleChange}
          maxLength={255}
          required
        />
      </div>

      <div className="form-group">
        <label htmlFor="description">Aprašymas</label>

        <textarea
          id="description"
          name="description"
          value={form.description}
          onChange={handleChange}
          rows={4}
        />
      </div>

      {isEditing && (
        <div className="form-group">
          <label htmlFor="is_active">Grupės būsena</label>

          <select
            id="is_active"
            name="is_active"
            value={form.is_active}
            onChange={handleChange}
          >
            <option value="true">Aktyvi</option>
            <option value="false">Neaktyvi</option>
          </select>
        </div>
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
              : 'Sukurti grupę'}
        </button>
      </div>
    </form>
  )
}

export default function AdminGroupsPage() {
  const [groups, setGroups] = useState([])
  const [view, setView] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    apiRequest('/admin/groups', {
      signal: controller.signal,
    })
      .then((data) => {
        if (!controller.signal.aborted) {
          setGroups(data)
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

  function handleSaved(savedGroup) {
    setGroups((previous) =>
      [
        ...previous.filter(
          (group) => group.group_id !== savedGroup.group_id
        ),
        savedGroup,
      ].sort((a, b) =>
        a.group_name.localeCompare(b.group_name, 'lt')
      )
    )

    setView(null)
  }

  if (view?.type === 'members') {
    return (
      <section>
        <div className="section-header">
          <h1>{view.group.group_name}</h1>

          <button
            className="secondary-button"
            onClick={() => setView(null)}
          >
            Grįžti į grupes
          </button>
        </div>

        <GroupMembers
          key={view.group.group_id}
          group={view.group}
        />
      </section>
    )
  }

  if (view?.type === 'edit') {
    return (
      <section>
        <h1>
          {view.group
            ? 'Grupės redagavimas'
            : 'Nauja specialistų grupė'}
        </h1>

        <GroupForm
          key={view.group?.group_id ?? 'new'}
          group={view.group}
          onSaved={handleSaved}
          onCancel={() => setView(null)}
        />
      </section>
    )
  }

  return (
    <section>
      <div className="section-header">
        <h1>Specialistų grupės</h1>

        <button
          disabled={loading || Boolean(error)}
          onClick={() => setView({
            type: 'edit',
            group: null,
          })}
        >
          Nauja grupė
        </button>
      </div>

      {loading && <p>Kraunamos grupės...</p>}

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
                <th>Pavadinimas</th>
                <th>Aprašymas</th>
                <th>Būsena</th>
                <th>Veiksmai</th>
              </tr>
            </thead>

            <tbody>
              {groups.map((group) => (
                <tr key={group.group_id}>
                  <td>{group.group_id}</td>
                  <td>{group.group_name}</td>
                  <td>{group.description || '—'}</td>

                  <td>
                    <span
                      className={
                        group.is_active
                          ? 'account-status active'
                          : 'account-status inactive'
                      }
                    >
                      {group.is_active ? 'Aktyvi' : 'Neaktyvi'}
                    </span>
                  </td>

                  <td>
                    <div className="table-actions">
                      <button
                        className="small-button"
                        onClick={() => setView({
                          type: 'edit',
                          group,
                        })}
                      >
                        Redaguoti
                      </button>

                      <button
                        className="small-button secondary-button"
                        onClick={() => setView({
                          type: 'members',
                          group,
                        })}
                      >
                        Nariai
                      </button>
                    </div>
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