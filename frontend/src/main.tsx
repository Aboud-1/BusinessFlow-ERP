import React from 'react'
import ReactDOM from 'react-dom/client'
import {BrowserRouter} from 'react-router-dom'
import {QueryClient,QueryClientProvider} from '@tanstack/react-query'
import {AuthProvider} from './lib/auth'
import {I18nProvider} from './lib/i18n'
import App from './App'
import './index.css'
const qc=new QueryClient({defaultOptions:{queries:{retry:1,refetchOnWindowFocus:false}}})
ReactDOM.createRoot(document.getElementById('root')!).render(<React.StrictMode><BrowserRouter><QueryClientProvider client={qc}><I18nProvider><AuthProvider><App/></AuthProvider></I18nProvider></QueryClientProvider></BrowserRouter></React.StrictMode>)
