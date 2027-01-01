import React, {useEffect, useMemo, useState} from "react";
import {createRoot} from "react-dom/client";
import {Search, Music2, Download, Library, Clock3, Globe2, Play, Headphones, Clapperboard} from "lucide-react";
import "./style.css";
const API = import.meta.env.VITE_API_URL || "";
function App(){
 const [lang,setLang]=useState("fa"), [tab,setTab]=useState("home"), [query,setQuery]=useState(""), [songs,setSongs]=useState([]);
 const fa=lang==="fa";
 useEffect(()=>{fetch(`${API}/api/songs`).then(r=>r.json()).then(setSongs).catch(()=>setSongs([]));},[]);
 const filtered=useMemo(()=>songs.filter(s=>(s.title+" "+s.artist).toLowerCase().includes(query.toLowerCase())),[songs,query]);
 const copy=(id)=>navigator.clipboard?.writeText(`https://t.me/PictorysBot?start=song_${id}`);
 return <main dir={fa?"rtl":"ltr"}>
  <header><div className="brand"><div className="logo"><Clapperboard size={25}/></div><div><b>PICTORY</b><small>VIDEO & MUSIC</small></div></div><button className="lang" onClick={()=>setLang(fa?"en":"fa")}><Globe2 size={16}/>{fa?"EN":"فا"}</button></header>
  <section className="hero"><span className="eyebrow">YOUR PERSONAL MEDIA SPACE</span><h1>{fa?"موسیقی و ویدئو، یک‌جا":"Music and video, in one place"}</h1><p>{fa?"آهنگ‌هایت را پیدا کن، ذخیره کن و دوباره گوش بده.":"Find, save and revisit your favorite tracks."}</p><div className="hero-glow"/></section>
  <div className="search"><Search size={18}/><input value={query} onChange={e=>setQuery(e.target.value)} placeholder={fa?"جست‌وجو در آرشیو آهنگ‌ها":"Search your music archive"}/></div>
  <nav><button className={tab==="home"?"active":""} onClick={()=>setTab("home")}><Headphones size={17}/>{fa?"خانه":"Home"}</button><button className={tab==="library"?"active":""} onClick={()=>setTab("library")}><Library size={17}/>{fa?"آرشیو":"Library"}</button><button className={tab==="history"?"active":""} onClick={()=>setTab("history")}><Clock3 size={17}/>{fa?"تازه‌ها":"Recent"}</button></nav>
  <section className="section-head"><div><span className="eyebrow">{fa?"کتابخانه موسیقی":"YOUR LIBRARY"}</span><h2>{tab==="history"?(fa?"تازه اضافه‌شده‌ها":"Recently added"):(fa?"آهنگ‌های آرشیو":"Archive tracks")}</h2></div><span className="count">{filtered.length} {fa?"آهنگ":"tracks"}</span></section>
  {filtered.length? <div className="tracks">{filtered.map((s,i)=><article className="track" key={s.id}><div className="cover"><Music2 size={22}/></div><div className="track-info"><b>{s.title}</b><small>{s.artist||"Unknown artist"}</small></div><button className="share" onClick={()=>copy(s.id)} title="Copy share link"><Play size={17}/></button></article>)}</div>:<div className="empty"><div className="empty-icon"><Music2 size={27}/></div><b>{fa?"هنوز آهنگی در آرشیو نیست":"Your library is empty"}</b><p>{fa?"یک فایل صوتی برای Pictory Bot بفرست تا اینجا نمایش داده شود.":"Send an audio file to Pictory Bot to see it here."}</p></div>}
  <footer><span>PICTORY</span><span>{fa?"ساخته‌شده برای کشف موسیقی":"Made for music discovery"}</span></footer>
 </main>
}
createRoot(document.getElementById("root")).render(<App/>);
