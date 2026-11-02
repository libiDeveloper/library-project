import { Link, Route, Routes } from 'react-router-dom'
import { RequireAdmin } from './auth'
import { PublicLayout } from './components/Layout'
import Home from './pages/Home'
import Login from './pages/Login'
import MyPlacement from './pages/MyPlacement'
import Register from './pages/Register'
import Assignment from './pages/admin/Assignment'
import Dashboard from './pages/admin/Dashboard'
import Hotels from './pages/admin/Hotels'
import Secretaries from './pages/admin/Secretaries'
import Users from './pages/admin/Users'
import Vacations from './pages/admin/Vacations'

function NotFound() {
  return (
    <div className="page stack center" style={{ paddingBlock: '4rem' }}>
      <h1>הדף לא נמצא</h1>
      <p className="muted">ייתכן שהקישור שגוי או שהדף הוסר.</p>
      <Link className="button" to="/">
        חזרה לדף הבית
      </Link>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Home />} />
        <Route path="register" element={<Register />} />
        <Route path="my-placement" element={<MyPlacement />} />
      </Route>

      <Route path="*" element={<NotFound />} />

      <Route path="admin/login" element={<Login />} />
      <Route
        path="admin"
        element={
          <RequireAdmin>
            <Dashboard />
          </RequireAdmin>
        }
      />
      <Route
        path="admin/vacations"
        element={
          <RequireAdmin>
            <Vacations />
          </RequireAdmin>
        }
      />
      <Route
        path="admin/hotels"
        element={
          <RequireAdmin>
            <Hotels />
          </RequireAdmin>
        }
      />
      <Route
        path="admin/secretaries"
        element={
          <RequireAdmin>
            <Secretaries />
          </RequireAdmin>
        }
      />
      <Route
        path="admin/users"
        element={
          <RequireAdmin>
            <Users />
          </RequireAdmin>
        }
      />
      <Route
        path="admin/assignment"
        element={
          <RequireAdmin>
            <Assignment />
          </RequireAdmin>
        }
      />
    </Routes>
  )
}
