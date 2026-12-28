import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { apiRequest } from '../api'

const initialForm = {
  title: '',
  description: '',
  location: '',
  affected_scope: '',
  work_continuity: '',
  alternative_available: '',
  safety_risk: '',
}

function SelectField({ name, label, options, value, onChange }) {
  return (
    <div className="form-group">
      <label htmlFor={name}>{label}</label>

      <select
        id={name}
        name={name}
        value={value}
        onChange={onChange}
        required
      >
        <option value="">Pasirinkite</option>

        {options.map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </select>
    </div>
  )
}

export default function NewTicketPage() {
  const [form, setForm] = useState(initialForm)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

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
    setLoading(true)

    try {
      await apiRequest('/tickets', {
        method: 'POST',
        body: {
          ...form,
          title: form.title.trim(),
          description: form.description.trim(),
          location: form.location.trim(),
          safety_risk: form.safety_risk === 'true',
        },
      })

      navigate('/tickets')
    } catch (err) {
      setError(
        err.status === 422
          ? 'Patikrinkite įvestus duomenis.'
          : err.message
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <section>
      <h1>Nauja užklausa</h1>

      <form className="form-card" onSubmit={handleSubmit}>
        <h2>Problemos informacija</h2>

        <div className="form-group">
          <label htmlFor="title">Užklausos tema</label>

          <input
            id="title"
            name="title"
            value={form.title}
            onChange={handleChange}
            minLength={3}
            maxLength={255}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="description">Problemos aprašymas</label>

          <textarea
            id="description"
            name="description"
            rows={5}
            value={form.description}
            onChange={handleChange}
            minLength={10}
            required
          />
        </div>

        <div className="form-group">
          <label htmlFor="location">Problemos vieta</label>

          <input
            id="location"
            name="location"
            value={form.location}
            onChange={handleChange}
            placeholder="Skyrius, kabinetas arba patalpa"
            maxLength={255}
            required
          />
        </div>

        <h2>Problemos poveikis ir skubumas</h2>

        <SelectField
          name="affected_scope"
          label="Kiek darbuotojų paveikė problema?"
          value={form.affected_scope}
          onChange={handleChange}
          options={[
            ['individual', 'Vieną darbuotoją'],
            ['multiple', 'Kelis darbuotojus'],
            ['department', 'Visą skyrių'],
            ['organization', 'Didelę organizacijos dalį'],
          ]}
        />

        <SelectField
          name="work_continuity"
          label="Ar galima tęsti darbą?"
          value={form.work_continuity}
          onChange={handleChange}
          options={[
            ['full', 'Taip, be apribojimų'],
            ['partial', 'Iš dalies'],
            ['none', 'Ne'],
          ]}
        />

        <SelectField
          name="alternative_available"
          label="Ar prieinamos alternatyvios darbo priemonės?"
          value={form.alternative_available}
          onChange={handleChange}
          options={[
            ['yes', 'Taip'],
            ['no', 'Ne'],
            ['not_applicable', 'Netaikoma'],
          ]}
        />

        <SelectField
          name="safety_risk"
          label="Ar problema kelia tiesioginį pavojų saugai?"
          value={form.safety_risk}
          onChange={handleChange}
          options={[
            ['true', 'Taip'],
            ['false', 'Ne'],
          ]}
        />

        {form.safety_risk === 'true' && (
          <p className="safety-notice">
            Užklausai bus suteiktas kritinis prioritetas.
          </p>
        )}

        {error && (
          <p className="error-message" role="alert">
            {error}
          </p>
        )}

        <div className="form-actions">
          <Link to="/tickets" className="secondary-button">
            Atšaukti
          </Link>

          <button type="submit" disabled={loading}>
            {loading ? 'Pateikiama...' : 'Pateikti užklausą'}
          </button>
        </div>
      </form>
    </section>
  )
}