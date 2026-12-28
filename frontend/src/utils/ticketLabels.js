
export const statusLabels = {
  new: 'Nauja',
  assigned: 'Priskirta',
  in_progress: 'Vykdoma',
  solved: 'Išspręsta',
  closed: 'Uždaryta',
}

export const priorityLabels = {
  low: 'Žemas',
  medium: 'Vidutinis',
  high: 'Aukštas',
  critical: 'Kritinis',
}

export const classificationLabels = {
  pending: 'Apdorojama',
  completed: 'Suklasifikuota',
  manual_review: 'Reikalinga peržiūra',
}

export function formatDate(value) {
  if (!value) return '—'

  return new Date(value).toLocaleString('lt-LT')
}

export const scopeLabels = {
  individual: 'Vienas darbuotojas',
  multiple: 'Keli darbuotojai',
  department: 'Visas skyrius',
  organization: 'Didelė organizacijos dalis',
}

export const continuityLabels = {
  full: 'Be apribojimų',
  partial: 'Iš dalies',
  none: 'Negalima tęsti darbo',
}

export const alternativeLabels = {
  yes: 'Taip',
  no: 'Ne',
  not_applicable: 'Netaikoma',
}

export const levelLabels = {
  low: 'Žemas',
  medium: 'Vidutinis',
  high: 'Aukštas',
}

export const methodLabels = {
  ml: 'Automatinis',
  manual: 'Rankinis',
}