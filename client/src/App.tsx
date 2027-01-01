import { Navigate, Route, Routes } from 'react-router'
import { AppShell } from './common/app-shell.tsx'
import { RequireSignIn } from './common/require-sign-in.tsx'
import { RegisterPage } from './accounts/pages/register-page.tsx'
import { ResetPasswordPage } from './accounts/pages/reset-password-page.tsx'
import { UsersPage } from './accounts/pages/users-page.tsx'
import { ModelVersionsPage } from './registry/pages/model-versions-page.tsx'
import { SignInPage } from './accounts/pages/sign-in-page.tsx'
import { CaseListPage } from './cases/pages/case-list-page.tsx'
import { CasePage } from './cases/pages/case-page.tsx'
import { CreateCasePage } from './cases/pages/create-case-page.tsx'
import { EditCasePage } from './cases/pages/edit-case-page.tsx'

function App() {
  return (
    <Routes>
      <Route path="/sign-in" element={<SignInPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route element={<RequireSignIn />}>
        <Route element={<AppShell />}>
          <Route path="/users" element={<UsersPage />} />
          <Route path="/models" element={<ModelVersionsPage />} />
          <Route path="/cases" element={<CaseListPage />} />
          <Route path="/cases/new" element={<CreateCasePage />} />
          <Route path="/cases/:caseId" element={<CasePage />} />
          <Route path="/cases/:caseId/edit" element={<EditCasePage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/cases" replace />} />
    </Routes>
  )
}

export default App
