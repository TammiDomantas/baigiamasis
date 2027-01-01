import { NavLink, Outlet } from 'react-router-dom'

const roleNames = {
  user: 'Darbuotojas',
  specialist: 'Specialistas',
  admin: 'Administratorius',
}

export default function AppLayout({ user, onLogout }) {
  const ticketListName = {
    user: 'Mano užklausos',
    specialist: 'Grupių užklausos',
    admin: 'Visos užklausos',
  }

  return (
    <div className="app-layout">
      <aside className="sidebar">
        <h2>Pagalbos tarnyba</h2>

        <nav>
          <NavLink to="/tickets" end>
            {ticketListName[user.role]}
          </NavLink>

          {user.role === 'user' && (
            <NavLink to="/tickets/new">
              Nauja užklausa
            </NavLink>
          )}
          {user.role === 'admin' && (
            <NavLink to="/manual-review">
              Rankinė peržiūra
            </NavLink>
          )}

          {user.role === 'admin' && (
            <NavLink to="/admin/users">
              Naudotojai
            </NavLink>
          )}

          {user.role === 'admin' && (
            <NavLink to="/admin/groups">
              Specialistų grupės
            </NavLink>
          )}

          {user.role === 'admin' && (
            <NavLink to="/admin/categories">
              Kategorijos
            </NavLink>
          )}

        </nav>
      </aside>

      <div className="app-main">
        <header className="topbar">
          <div className="account-info">
            <strong>{user.full_name}</strong>
            <span>{roleNames[user.role]}</span>
          </div>

          <button onClick={onLogout}>
            Atsijungti
          </button>
        </header>

        <main className="page-content">
          <Outlet />
        </main>
      </div>
    </div>
  )
}