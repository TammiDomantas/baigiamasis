const TOKEN_KEY = 'helpdesk_access_token'

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY)
}

export function saveToken(token) {
  sessionStorage.setItem(TOKEN_KEY, token)
}

export function removeToken() {
  sessionStorage.removeItem(TOKEN_KEY)
}

export async function apiRequest(
  path,
  {
    method = 'GET',
    body,
    token = getToken(),
    signal,
  } = {}
) {
  const headers = {}

  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  let response

  try {
    response = await fetch(`/api${path}`, {
      method,
      headers,
      body: body !== undefined
        ? JSON.stringify(body)
        : undefined,
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }

    throw new Error('Nepavyko prisijungti prie serverio.')
  }

  const data = await response.json().catch(() => null)

  if (!response.ok) {
    // automatically log out when the session expires
    if (response.status === 401 && token && token === getToken()) {
      removeToken()
      window.dispatchEvent(new Event('auth:expired'))
    }

    const error = new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : 'Nepavyko įvykdyti užklausos.'
    )

    error.status = response.status
    error.detail = data?.detail

    throw error
  }

  return data
}