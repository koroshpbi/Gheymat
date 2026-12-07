import { useEffect, useState } from 'react';
import { useData } from './lib/data';
import Home from './pages/Home'; import Search from './pages/Search'; import Product from './pages/Product';
import Compare from './pages/Compare'; import Profile from './pages/Profile'; import Admin from './pages/Admin';
const useHash = () => { const [h, s] = useState(location.hash.slice(1) || '/'); useEffect(() => { const f = () => { s(location.hash.slice(1) || '/'); scrollTo(0, 0); }; addEventListener('hashchange', f); return () => removeEventListener('hashchange', f); }, []); return h; };
export default function App() {
  const hash = useHash(); const data = useData();
  const [path, qs] = hash.split('?'); const parts = path.split('/').filter(Boolean); const q = new URLSearchParams(qs ?? '');
  let page;
  switch (parts[0]) {
    case 'search': page = <Search data={data} q={q.get('q') ?? ''} cat={q.get('cat') ?? ''} />; break;
    case 'p': page = <Product data={data} id={decodeURIComponent(parts[1] ?? '')} />; break;
    case 'compare': page = <Compare data={data} />; break;
    case 'me': page = <Profile />; break;
    case 'admin': page = <Admin data={data} />; break;
    default: page = <Home data={data} />;
  }
  const nav = [['/', 'خانه', '🏠'], ['/search', 'جست‌وجو', '🔎'], ['/compare', 'مقایسه', '⚖️'], ['/me', 'پروفایل', '👤']];
  return (<><main className="wrap">{page}</main>
    <nav className="tabs">{nav.map(([p, l, i]) => <a key={p} href={'#' + p} className={('/' + (parts[0] ?? '')) === p ? 'on' : ''}><span>{i}</span>{l}</a>)}</nav></>);
}
