import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
const t = localStorage.getItem('gh-theme'); if (t) document.documentElement.dataset.theme = t;
createRoot(document.getElementById('root')!).render(<App />);
if ('serviceWorker' in navigator && location.protocol !== 'file:') navigator.serviceWorker.register('./sw.js').catch(() => {});
