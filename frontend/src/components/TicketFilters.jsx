import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import {
  priorityLabels,
  statusLabels,
} from '../utils/ticketLabels'

const initialFilters = {
  category_id: '',
  priority_id: '',
  status_id: '',
  group_id: '',
  specialist_id: '',
}

function FilterField({ name, label, value, options, onChange, disabled }) {
  return (
    <div className="form-group">
      <label htmlFor={name}>{label}</label>

      <select
        id={name}
        name={name}
        value={value}
        onChange={onChange}
        disabled={disabled}
      >
        <option value="">Visos reikšmės</option>

        {options.map((option) => (
          <option key={option.id} value={option.id}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  )
}

export default function TicketFilters({ onApply, manualReview }) {
  const [filters, setFilters] = useState(initialFilters)
  const [options, setOptions] = useState(null)
  const [specialistOptions, setSpecialistOptions] = useState(null)
  const [error, setError] = useState('')
  const groupId = filters.group_id

  // load available filter values
  useEffect(() => {
    const controller = new AbortController()
    const config = {
      signal: controller.signal,
    }

    Promise.all([
      apiRequest('/categories?include_inactive=true', config),
      apiRequest('/priorities?include_inactive=true', config),
      apiRequest('/statuses', config),
      apiRequest('/groups', config),
    ])
      .then(([categories, priorities, statuses, groups]) => {
        if (!controller.signal.aborted) {
          setOptions({ categories, priorities, statuses, groups })
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err.message)
        }
      })

    return () => controller.abort()
  }, [])

  // update specialists when the selected group changes
  useEffect(() => {
    if (manualReview) return
    const controller = new AbortController()

    const path = groupId
      ? `/specialists?group_id=${groupId}`
      : '/specialists'

    apiRequest(path, { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setSpecialistOptions({
            groupId,
            data,
            error: '',
          })
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setSpecialistOptions({
            groupId,
            data: [],
            error: err.message,
          })
        }
      })

    return () => controller.abort()
  }, [groupId, manualReview])

  function handleChange(event) {
    const { name, value } = event.target

    setFilters((previous) => ({
      ...previous,
      [name]: value,

      // reset specialist selection when group changes
      ...(name === 'group_id' ? { specialist_id: '' } : {}),
    }))
  }

  function handleSubmit(event) {
    event.preventDefault()

    const activeFilters = Object.fromEntries(
      Object.entries(filters).filter(([, value]) => value !== '')
    )

    onApply(activeFilters)
  }

  function handleReset() {
    setFilters(initialFilters)
    onApply({})
  }

  const specialistsLoading =
    specialistOptions?.groupId !== groupId

  if (error) {
    return <p className="error-message">{error}</p>
  }

  if (!options) {
    return <p>Kraunami filtrai...</p>
  }

  return (
    <form className="filter-card" onSubmit={handleSubmit}>
      <div className="filter-grid">
        {!manualReview && (
          <FilterField
            name="category_id"
            label="Kategorija"
            value={filters.category_id}
            onChange={handleChange}
            options={options.categories.map((category) => ({
              id: category.category_id,
              label: category.category_name,
            }))}
          />
        )}

        <FilterField
          name="priority_id"
          label="Prioritetas"
          value={filters.priority_id}
          onChange={handleChange}
          options={options.priorities.map((priority) => ({
            id: priority.priority_id,
            label: priorityLabels[priority.priority_name]
              || priority.priority_name,
          }))}
        />

        <FilterField
          name="status_id"
          label="Būsena"
          value={filters.status_id}
          onChange={handleChange}
          options={options.statuses.map((status) => ({
            id: status.status_id,
            label: statusLabels[status.status_name]
              || status.status_name,
          }))}
        />

        {!manualReview && (
          <>
            <FilterField
              name="group_id"
              label="Specialistų grupė"
              value={filters.group_id}
              onChange={handleChange}
              options={options.groups.map((group) => ({
                id: group.group_id,
                label: group.is_active
                  ? group.group_name
                  : `${group.group_name} (neaktyvi)`,
              }))}
            />

            <FilterField
              name="specialist_id"
              label="Atsakingas specialistas"
              value={filters.specialist_id}
              onChange={handleChange}
              disabled={specialistsLoading}
              options={
                specialistsLoading
                  ? []
                  : specialistOptions.data.map((specialist) => ({
                      id: specialist.user_id,
                      label: specialist.full_name,
                    }))
              }
            />
          </>
        )}
      </div>

      {!manualReview && specialistOptions?.error && (
        <p className="error-message">
          {specialistOptions.error}
        </p>
      )}

      <div className="filter-actions">
        <button
          type="button"
          className="secondary-button"
          onClick={handleReset}
        >
          Išvalyti filtrus
        </button>

        <button type="submit">
          Filtruoti
        </button>
      </div>
    </form>
  )
}