import { useEffect, useState } from 'react'
import { apiRequest } from '../api'
import { priorityLabels } from '../utils/ticketLabels'

function EditSelect({
    name,
    label,
    currentId,
    options,
    disabled,
    buttonLabel,
    onSave,
}) {
    const [value, setValue] = useState(String(currentId ?? ''))
    function handleSubmit(event) {
        event.preventDefault()

        if (!value || disabled) return

        onSave(Number(value))
    }

    return (
        <form className="processing-form" onSubmit={handleSubmit}>
            <div className="form-group">
                <label htmlFor={name}>{label}</label>

                <select
                    id={name}
                    value={value}
                    onChange={(e) => setValue(e.target.value)}
                    disabled={disabled}
                    required
                >
                    <option value="">Pasirinkite</option>

                    {options.map((option) => (
                        <option key={option.id} value={option.id}>
                            {option.label}
                        </option>
                    ))}
                </select>
            </div>

            <button
                type="submit"
                disabled={
                    disabled ||
                    !options.some((option) => option.id === Number(value)) ||
                    Number(value) === currentId
                }
            >
                {buttonLabel}
            </button>
        </form>
    )
}

export default function TicketProcessing({
    ticket,
    user,
    busy,
    onUpdateField,
}) {
    const [options, setOptions] = useState(null)
    const [error, setError] = useState('')

    const canClassify = ticket.priority_id != null

    const canChangeGroup =
        user.role === 'admin' &&
        ticket.classification_status === 'completed' &&
        ticket.category_id != null

    useEffect(() => {
        const controller = new AbortController()
        const requestOptions = {
            signal: controller.signal,
        }

        Promise.all([
            apiRequest('/priorities', requestOptions),
            apiRequest('/categories', requestOptions),
            canChangeGroup
                ? apiRequest('/groups', requestOptions)
                : Promise.resolve([]),
        ])
            .then(([priorities, categories, groups]) => {
                if (!controller.signal.aborted) {
                    setOptions({ priorities, categories, groups })
                }
            })
            .catch((err) => {
                if (!controller.signal.aborted) {
                    setError(err.message)
                }
            })

        return () => controller.abort()
    }, [canChangeGroup])

    if (error) {
        return <p className="error-message">{error}</p>
    }

    if (!options) {
        return <p>Kraunami pasirinkimai...</p>
    }

    const priorities = options.priorities
        .filter((priority) => (
            !ticket.safety_risk ||
            priority.priority_name === 'critical'
        ))
        .map((priority) => ({
            id: priority.priority_id,
            label:
                priorityLabels[priority.priority_name] ||
                priority.priority_name,
        }))

    const categories = options.categories.map((category) => ({
        id: category.category_id,
        label: `${category.category_name} — ${category.default_group_name}`,
    }))

    const groups = options.groups
        .filter((group) => group.is_active)
        .map((group) => ({
            id: group.group_id,
            label: group.group_name,
        }))

    function handleCategoryChange(categoryId) {
        const category = options.categories.find(
            (item) => item.category_id === categoryId
        )

        if (
            category.default_group_id !== ticket.assigned_group_id &&
            !window.confirm(
                `Užklausa bus nukreipta grupei „${category.default_group_name}“. Netinkamas specialisto priskyrimas bus panaikintas. Ar tęsti?`
            )
        ) {
            return
        }

        onUpdateField('classification', {
            category_id: categoryId,
        })
    }

    return (
        <div className="processing-controls">
            {ticket.classification_status === 'manual_review' && (
                <p className="review-notice">
                    Užklausai reikalingas rankinis klasifikavimas.
                </p>
            )}

            <EditSelect
                name="priority"
                label="Prioritetas"
                currentId={ticket.priority_id}
                options={priorities}
                disabled={busy}
                buttonLabel="Išsaugoti prioritetą"
                onSave={(priorityId) => onUpdateField('priority', {
                    priority_id: priorityId,
                })}
            />

            {ticket.safety_risk && (
                <p className="muted-text">
                    Dėl pavojaus saugai prioritetas turi būti kritinis.
                </p>
            )}

            <EditSelect
                name="category"
                label="Kategorija"
                currentId={ticket.category_id}
                options={categories}
                disabled={busy || !canClassify}
                buttonLabel="Išsaugoti kategoriją"
                onSave={handleCategoryChange}
            />

            {!canClassify && (
                <p className="muted-text">
                    Pirmiausia nustatykite užklausos prioritetą.
                </p>
            )}

            {canChangeGroup && (
                <EditSelect
                    name="group"
                    label="Atsakinga specialistų grupė"
                    currentId={ticket.assigned_group_id}
                    options={groups}
                    disabled={busy}
                    buttonLabel="Pakeisti grupę"
                    onSave={(groupId) => onUpdateField('group', {
                        group_id: groupId,
                    })}
                />
            )}
        </div>
    )
}