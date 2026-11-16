import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './auth'
// גופנים עבריים ארוזים מקומית (לא דרך CDN) — עובדים בסביבה מסוננת
import '@fontsource/assistant/hebrew-200.css'
import '@fontsource/assistant/hebrew-300.css'
import '@fontsource/assistant/hebrew-400.css'
import '@fontsource/assistant/hebrew-500.css'
import '@fontsource/assistant/hebrew-600.css'
import '@fontsource/assistant/hebrew-700.css'
import '@fontsource/assistant/hebrew-800.css'
import '@fontsource/secular-one/hebrew-400.css'
import '@fontsource/varela-round/hebrew-400.css'
import './styles.css'

const container = document.getElementById('root')
if (!container) throw new Error('לא נמצא אלמנט #root בדף')

createRoot(container).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <App />
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
)
