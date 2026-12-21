// Inline vector artwork stays sharp at every card size and works without a CDN.
const palettes = [
  ["#e7dfff", "#754dfc", "#362071", "#b8a3ff"],
  ["#d9edff", "#2984ff", "#123d8b", "#8cc8ff"],
  ["#ffe7cc", "#ff793b", "#7a301d", "#ffb377"],
  ["#cef4eb", "#00ae8b", "#095648", "#66dfc7"],
  ["#ffdde7", "#f55a87", "#94264f", "#ffa5bd"],
  ["#fff3b8", "#f3b316", "#774515", "#ffdc5f"],
];
const motifs = [/ai\b|llm|machine|нейро/i, /frontend|react|css|html/i, /security|безопас/i,
  /database|sql|баз[ыа]/i, /api-design|graph|network|сети/i, /backend|python|fastapi/i];

export function Cover({ id }: { id: string }) {
  const match = motifs.findIndex(pattern => pattern.test(id));
  const index = match < 0 ? [...id].reduce((n, ch) => n + ch.charCodeAt(0), 0) % palettes.length : match;
  const [paper, ink, dark, light] = palettes[index];
  return <svg className="cover" viewBox="0 0 380 156" preserveAspectRatio="xMidYMid slice" aria-hidden>
    <rect width="380" height="156" fill={paper}/>
    <g fill="none" stroke={ink} opacity=".18">
      {Array.from({length: 6}, (_, i) => <ellipse key={i} cx="190" cy="80" rx={122+i*23} ry={39+i*14}
        transform={`rotate(${index % 2 ? 15 : -15} 190 80)`}/>)}
    </g>
    <g fill={ink}>
      <path d="M76 91q0 12 12 12-12 0-12 12 0-12-12-12 12 0 12-12M288 38q0 9 9 9-9 0-9 9 0-9-9-9 9 0 9-9"/>
      <circle cx="104" cy="45" r="3"/><circle cx="304" cy="102" r="3"/>
    </g>
    <g stroke={dark} strokeWidth="2.6" strokeLinejoin="round" strokeLinecap="round">
      {index === 0 && <g transform="rotate(-12 190 78)">
        <rect x="147" y="48" width="96" height="79" rx="24" fill={ink}/>
        <rect x="139" y="39" width="96" height="80" rx="24" fill="white"/>
        <path d="M187 39V25" fill="none"/><circle cx="187" cy="22" r="6" fill={ink}/>
        <rect x="150" y="56" width="74" height="42" rx="17" fill={dark}/>
        <path d="M172 73v8m29-8v8" stroke={light} strokeWidth="8"/>
        <path d="M180 104q6 6 13 0" fill="none"/>
        <rect x="129" y="66" width="10" height="27" rx="4" fill={light}/>
        <rect x="235" y="66" width="10" height="27" rx="4" fill={light}/>
      </g>}
      {index === 1 && <g transform="rotate(-9 190 78)">
        <rect x="135" y="44" width="122" height="87" rx="10" fill={ink}/>
        <rect x="126" y="33" width="122" height="87" rx="10" fill="white"/>
        <path d="M126 55h122" /><path d="M138 44h1m9 0h1m9 0h1" strokeWidth="5"/>
        <path d="m169 75-16 11 16 11m37-22 16 11-16 11m-13-31-12 38" fill="none" stroke={ink} strokeWidth="7"/>
      </g>}
      {index === 2 && <g transform="rotate(10 190 75)">
        <path d="m200 23 48 18v34q0 39-48 62l-12-3-35-88z" fill={ink}/>
        <path d="m188 18 48 18v34q0 41-48 64-48-23-48-64V36z" fill="white"/>
        <path d="m188 32 36 14v24q0 29-36 50-36-21-36-50V46z" fill={light}/>
        <path d="m171 74 11 12 24-27" fill="none" strokeWidth="9"/>
      </g>}
      {index === 3 && [94,65,36].map(y => <g key={y} transform={`translate(190 ${y})`}>
        <path d="M-50 0v25a50 16 0 0 0 100 0V0" fill={y===65?"white":ink}/>
        <ellipse rx="50" ry="16" fill={light}/>
        <circle cx="-31" cy="22" r="3" fill="white"/>
        <path d="M12 24q12-1 23-5" fill="none"/>
      </g>)}
      {index === 4 && <g transform="rotate(-10 190 78)">
        <path d="M190 33 130 105 250 105zM190 33v47l60 25m-60-25-60 25" strokeWidth="5" fill="none"/>
        {[[190,33],[130,105],[250,105],[190,80]].map(([cx,cy],j)=><g key={j}>
          <circle cx={cx+3} cy={cy+6} r={17} fill={dark}/><circle cx={cx} cy={cy} r={17} fill={j===3?"white":ink}/>
        </g>)}
      </g>}
      {index === 5 && [80,53,26].map((y,j) => <g key={y} transform={`translate(190 ${y})`}>
        <path d="m-58 24 58 23 58-23v12L0 60l-58-24z" fill={ink}/>
        <path d="M0 0 58 24 0 47-58 24z" fill={j===2?"white":light}/>
        <path d="M0 47v13"/><path d="m-44 36 10 4"/>
      </g>)}
    </g>
  </svg>;
}

export function HeroArt() {
  return <svg className="hero-art" aria-hidden viewBox="0 0 490 252" fill="none">
    <g stroke="#769afe" opacity=".25">
      {Array.from({length: 16}, (_,i) => <path key={i} d={`M${i*36-40} 0v252`}/>)}
      {Array.from({length: 8}, (_,i) => <path key={i} d={`M0 ${i*36}h490`}/>)}
    </g>
    <ellipse cx="250" cy="134" rx="220" ry="69" transform="rotate(-16 250 134)" stroke="#6085fa" strokeDasharray="5 6" strokeWidth="2"/>
    <path d="M94 201q-45 7-43-18t34-10q10 13-14 16t-45-61" stroke="#5275df" strokeWidth="2" strokeLinecap="round"/>
    <path d="M19 142l6-17 17 7" stroke="#5275df" strokeWidth="2.5" strokeLinejoin="round"/>
    <g stroke="#112965" strokeWidth="3" strokeLinejoin="round" strokeLinecap="round">
      <g transform="rotate(-9 245 135)">
        <path d="M137 52q2-13 15-13h186q17 0 15 15l-15 130H120z" fill="#284aba"/>
        <path d="M127 51q2-12 14-12h186q15 0 13 15l-15 130H110z" fill="#5075ff"/>
        <path d="m139 54 187 0-13 115H125z" fill="#fff"/>
        <path d="m110 184 228 0 53 27-1 8q-1 6-10 6H168q-9 0-16-4l-42-28z" fill="#3156d9"/>
        <path d="M110 184h228l53 27H159z" fill="#bbd1ff"/>
        <path d="M144 190h173l18 8H159z" fill="#668dff" strokeWidth="1.8"/>
        <path d="M220 203h46l8 4h-46z" fill="white" strokeWidth="1.3"/>
        <path d="m139 54 187 0-2 20H137z" fill="#d3e1ff"/>
        <path d="M150 64h1m9 0h1m9 0h1" strokeWidth="5"/>
        <path d="m202 102-24 15 20 17m61-32 21 15-25 17m-12-41-25 50" stroke="#305aff" strokeWidth="10"/>
      </g>
      <g transform="rotate(12 347 86)">
        <rect x="308" y="46" width="94" height="70" rx="16" fill="#c94733"/>
        <rect x="303" y="40" width="94" height="70" rx="16" fill="#ff835f"/>
        <path d="M341 56v38l30-19z" fill="white"/>
      </g>
      <path d="M82 25q4 34 36 38-32 4-36 38-5-34-37-38 32-4 37-38z" fill="#ffdc45"/>
      <path d="M417 136q2 22 24 25-22 2-24 25-3-23-24-25 21-3 24-25z" fill="#fff"/>
      <path d="m118 15 4 12m-22-9 6 9m25 3 7-9" strokeWidth="2.5"/>
      <path d="m153 150-22 60-11-23-26-2z" fill="#ffdd49"/>
    </g>
    <circle cx="449" cy="88" r="7" fill="#4f71fd"/><circle cx="75" cy="127" r="5" fill="#4f71fd"/>
  </svg>;
}
