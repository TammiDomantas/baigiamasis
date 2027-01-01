import { useEffect, useState } from 'react'
import { apiRequest } from '../api'

function CategoryForm({ category, groups, onSaved, onCancel }) {
  const [form, setForm] = useState({
    description: category.description ?? '',
    default_group_id: String(category.default_group_id),
    is_active: String(category.is_active),
  })

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const availableGroups = groups.filter(
    (group) =>
      group.is_active ||
      group.group_id === category.default_group_id
  )

  const selectedGroup = groups.find(
    (group) => group.group_id === Number(form.default_group_id)
  )

  const invalidMapping =
    form.is_active === 'true' &&
    !selectedGroup?.is_active

  function handleChange(event) {
    const { name, value } = event.target

    setForm((previous) => ({
      ...previous,
      [name]: value,
    }))
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (invalidMapping) return

    setSaving(true)
    setError('')

    try {
      const body = {
        description: form.description.trim() || null,
        is_active: form.is_active === 'true',
      }

      // only submit the group if the mapping has changed
      if (
        Number(form.default_group_id) !== category.default_group_id
      ) {
        body.default_group_id = Number(form.default_group_id)
      }

      const savedCategory = await apiRequest(
        `/admin/categories/${category.category_id}`,
        {
          method: 'PATCH',
          body,
        }
      )

      onSaved(savedCategory)
    } catch (err) {
      const messages = {
        'Specialist group is inactive':
          'Pasirinkta specialistų grupė yra neaktyvi.',
        'Active category requires an active specialist group':
          'Aktyviai kategorijai turi būti priskirta aktyvi specialistų grupė.',
      }

      setError(messages[err.message] || err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="form-card" onSubmit={handleSubmit}>
      <div className="form-group">
        <label htmlFor="category_name">
          Kategorijos pavadinimas
        </label>

        <input
          id="category_name"
          value={category.category_name}
          readOnly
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

      <div className="form-group">
        <label htmlFor="default_group_id">
          Atsakinga specialistų grupė
        </label>

        <select
          id="default_group_id"
          name="default_group_id"
          value={form.default_group_id}
          onChange={handleChange}
          required
        >
          {availableGroups.map((group) => (
            <option key={group.group_id} value={group.group_id}>
              {group.is_active
                ? group.group_name
                : `${group.group_name} (neaktyvi)`}
            </option>
          ))}
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="is_active">
          Kategorijos būsena
        </label>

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

      {invalidMapping && (
        <p className="error-message">
          Aktyviai kategorijai turi būti priskirta aktyvi
          specialistų grupė.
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

        <button
          type="submit"
          disabled={saving || invalidMapping}
        >
          {saving ? 'Išsaugoma...' : 'Išsaugoti pakeitimus'}
        </button>
      </div>
    </form>
  )
}

export default function AdminCategoriesPage() {
  const [categories, setCategories] = useState([])
  const [groups, setGroups] = useState([])
  const [selectedCategory, setSelectedCategory] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    const config = {
      signal: controller.signal,
    }

    Promise.all([
      apiRequest('/admin/categories', config),
      apiRequest('/admin/groups', config),
    ])
      .then(([categoryData, groupData]) => {
        if (!controller.signal.aborted) {
          setCategories(categoryData)
          setGroups(groupData)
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

  function handleSaved(savedCategory) {
    setCategories((previous) =>
      previous.map((category) =>
        category.category_id === savedCategory.category_id
          ? savedCategory
          : category
      )
    )

    setSelectedCategory(null)
  }

  if (selectedCategory) {
    return (
      <section>
        <h1>Kategorijos redagavimas</h1>

        <CategoryForm
          key={selectedCategory.category_id}
          category={selectedCategory}
          groups={groups}
          onSaved={handleSaved}
          onCancel={() => setSelectedCategory(null)}
        />
      </section>
    )
  }

  return (
    <section>
      <h1>Kategorijų valdymas</h1>

      {loading && <p>Kraunamos kategorijos...</p>}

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
                <th>Kategorija</th>
                <th>Aprašymas</th>
                <th>Atsakinga grupė</th>
                <th>Būsena</th>
                <th>Veiksmai</th>
              </tr>
            </thead>

            <tbody>
              {categories.map((category) => (
                <tr key={category.category_id}>
                  <td>{category.category_id}</td>
                  <td>{category.category_name}</td>
                  <td>{category.description || '—'}</td>

                  <td>
                    {category.default_group_name}

                    {!category.default_group_is_active && (
                      <span className="muted-text">
                        {' '}(neaktyvi)
                      </span>
                    )}
                  </td>

                  <td>
                    <span
                      className={
                        category.is_active
                          ? 'account-status active'
                          : 'account-status inactive'
                      }
                    >
                      {category.is_active
                        ? 'Aktyvi'
                        : 'Neaktyvi'}
                    </span>
                  </td>

                  <td>
                    <button
                      className="small-button"
                      onClick={() => setSelectedCategory(category)}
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