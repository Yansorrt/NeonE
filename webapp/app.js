/* ============================================================
   NEON EMPIRE — WebApp Frontend
   ============================================================ */

const tg = window.Telegram?.WebApp;
let USER_ID = null;
let USER_DATA = null;
let currentView = 'home';
let currentTopMode = 'balance';
let tickInterval = null;
let expTimer = null;

// ========== УТИЛИТЫ ==========
function fmt(n) {
    if (n >= 1e15) return (n / 1e15).toFixed(2) + 'Qa';
    if (n >= 1e12) return (n / 1e12).toFixed(2) + 'T';
    if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B';
    if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M';
    if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
    return Math.floor(n).toString();
}

function toast(msg, type = 'success') {
    const t = document.createElement('div');
    t.className = `toast ${type}`;
    t.textContent = msg;
    document.getElementById('toastContainer').appendChild(t);
    setTimeout(() => t.remove(), 3000);
}

async function api(path, data) {
    const r = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(data),
    });
    const json = await r.json();
    if (!r.ok) throw new Error(json.detail || 'Ошибка');
    return json;
}

// ========== ИНИЦИАЛИЗАЦИЯ ==========
async function init() {
    if (tg) {
        tg.ready();
        tg.expand();
        tg.setHeaderColor('#0b0e1a');
        tg.setBackgroundColor('#0b0e1a');
    }

    // Получаем user_id
    if (tg?.initDataUnsafe?.user?.id) {
        USER_ID = tg.initDataUnsafe.user.id;
    } else {
        // Fallback для разработки (открой в браузере — предложит ввести ID)
        const saved = localStorage.getItem('dev_user_id');
        if (saved) USER_ID = parseInt(saved);
        else {
            const id = prompt('Dev mode: введи свой Telegram ID', '123456789');
            if (!id) return;
            USER_ID = parseInt(id);
            localStorage.setItem('dev_user_id', id);
        }
    }

    await loadUser();
    document.getElementById('loading').classList.add('hidden');
    document.getElementById('main').classList.remove('hidden');
    setupNav();
    setupHandlers();
    switchView('home');
    startTicker();
}

async function loadUser() {
    try {
        const d = await api('/api/auth', {
            user_id: USER_ID,
            username: tg?.initDataUnsafe?.user?.username || '',
            first_name: tg?.initDataUnsafe?.user?.first_name || 'Игрок',
        });
        USER_DATA = d;
        updateTopbar();
        renderCurrentView();
    } catch (e) {
        toast('Ошибка загрузки: ' + e.message, 'error');
    }
}

function updateTopbar() {
    if (!USER_DATA) return;
    const u = USER_DATA.user;
    document.getElementById('balance').textContent = fmt(u.balance);
    document.getElementById('income').textContent = USER_DATA.income_per_sec.toFixed(1);
    document.getElementById('energy').textContent = u.energy;
}

// ========== NAV ==========
function setupNav() {
    document.querySelectorAll('.bn-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const view = btn.dataset.view;
            if (view === 'more') {
                document.getElementById('moreMenu').classList.toggle('hidden');
                return;
            }
            document.getElementById('moreMenu').classList.add('hidden');
            switchView(view);
        });
    });
    document.querySelectorAll('.more-item').forEach(btn => {
        btn.addEventListener('click', () => {
            document.getElementById('moreMenu').classList.add('hidden');
            switchView(btn.dataset.view);
        });
    });
}

function switchView(view) {
    currentView = view;
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const el = document.getElementById('view-' + view);
    if (el) el.classList.add('active');

    document.querySelectorAll('.bn-btn').forEach(b => {
        b.classList.toggle('active', b.dataset.view === view);
    });

    renderCurrentView();
}

function renderCurrentView() {
    if (!USER_DATA) return;
    switch (currentView) {
        case 'home': renderHome(); break;
        case 'mine': renderMine(); break;
        case 'business': renderBusiness(); break;
        case 'market': renderMarket(); break;
        case 'arena': loadArena(); break;
        case 'expeditions': renderExpeditions(); break;
        case 'quests': loadQuests(); break;
        case 'friends': loadFriends(); break;
        case 'clan': loadClan(); break;
        case 'chat': loadChat(); break;
        case 'stats': loadStats(); break;
    }
}

// ========== HOME ==========
function renderHome() {
    const u = USER_DATA.user;
    document.getElementById('profileName').textContent = u.first_name || 'Игрок';
    document.getElementById('profileLevel').textContent = u.level;
    document.getElementById('sBalance').textContent = fmt(u.balance);
    document.getElementById('sIncome').textContent = USER_DATA.income_per_sec.toFixed(1);
    document.getElementById('sRep').textContent = u.reputation;
    document.getElementById('sWins').textContent = u.wins;
    document.getElementById('sHoldings').textContent = fmt(USER_DATA.holdings_value || 0);
    document.getElementById('sFriends').textContent = USER_DATA.friends_count || 0;

    const btn = document.getElementById('dailyBtn');
    const now = Math.floor(Date.now() / 1000);
    const left = 86400 - (now - u.last_daily);
    if (left > 0) {
        btn.disabled = true;
        btn.textContent = `⏳ Бонус через ${Math.floor(left / 3600)}ч ${Math.floor((left % 3600) / 60)}м`;
    } else {
        btn.disabled = false;
        btn.textContent = '🎁 Забрать ежедневный бонус';
    }
}

// ========== MINE ==========
function renderMine() {
    const grid = document.getElementById('mineGrid');
    const resources = USER_DATA.config.mine_resources;
    grid.innerHTML = '';
    Object.entries(resources).forEach(([id, r]) => {
        const card = document.createElement('div');
        card.className = 'mine-card';
        card.dataset.rid = id;
        card.innerHTML = `
            <div class="mine-card-emoji">${r.emoji}</div>
            <div class="mine-card-name">${r.name}</div>
            <div class="mine-card-reward">+${r.value} NEON</div>
            <div class="mine-card-cost">-${r.energy}⚡ · кулдаун ${r.cooldown}с</div>
        `;
        card.addEventListener('click', () => doMine(id));
        grid.appendChild(card);
    });
}

async function doMine(rid) {
    try {
        const r = await api('/api/mine', { user_id: USER_ID, resource_id: rid });
        toast(`✅ +${r.gained} NEON`, 'success');
        await loadUser();
        renderMine();
    } catch (e) {
        toast(e.message, 'error');
    }
}

// ========== BUSINESS ==========
function renderBusiness() {
    const list = document.getElementById('businessList');
    const businesses = USER_DATA.config.businesses;
    const owned = USER_DATA.businesses || {};
    list.innerHTML = '';
    businesses.forEach(b => {
        const cnt = owned[b.id] || 0;
        const can = USER_DATA.user.balance >= b.cost;
        const card = document.createElement('div');
        card.className = 'business-card';
        card.innerHTML = `
            <div class="business-icon">${b.emoji}</div>
            <div class="business-info">
                <div class="business-name">${b.name} <span style="color:#ffaa00">(у тебя: ${cnt})</span></div>
                <div class="business-desc">Стоимость: ${fmt(b.cost)} NEON</div>
                <div class="business-income">+${b.income} NEON/мин за каждый</div>
            </div>
            <button class="business-btn" data-bid="${b.id}" ${!can ? 'disabled' : ''}>
                ${can ? 'КУПИТЬ' : 'МАЛО'}
            </button>
        `;
        list.appendChild(card);
    });
    list.querySelectorAll('.business-btn').forEach(btn => {
        btn.addEventListener('click', async () => {
            try {
                await api('/api/buy_business', { user_id: USER_ID, business_id: btn.dataset.bid });
                toast('✅ Куплено!', 'success');
                await loadUser();
                renderBusiness();
            } catch (e) { toast(e.message, 'error'); }
        });
    });
}

// ========== MARKET ==========
function renderMarket() {
    const list = document.getElementById('marketList');
    const assets = USER_DATA.config.market_assets;
    const prices = USER_DATA.prices || {};
    const holdings = USER_DATA.holdings || {};
    list.innerHTML = '';
    assets.forEach(a => {
        const price = prices[a.id] || a.base;
        const have = holdings[a.id] || 0;
        const card = document.createElement('div');
        card.className = 'market-item';
        card.innerHTML = `
            <div class="market-head">
                <div class="market-emoji">${a.emoji}</div>
                <div>
                    <div class="market-name">${a.name}</div>
                    <div class="market-price">${fmt(price)} NEON</div>
                    <div class="market-have">У тебя: ${have}</div>
                </div>
            </div>
            <div class="market-btns">
                <button class="btn-buy" data-aid="${a.id}" data-amount="1">🛒 Купить 1</button>
                <button class="btn-buy" data-aid="${a.id}" data-amount="10">🛒 x10</button>
                <button class="btn-sell" data-aid="${a.id}" data-amount="1" ${have < 1 ? 'disabled' : ''}>💵 Продать 1</button>
                <button class="btn-sell" data-aid="${a.id}" data-amount="all" ${have < 1 ? 'disabled' : ''}>💵 Всё</button>
            </div>
        `;
        list.appendChild(card);
    });
    list.querySelectorAll('.btn-buy').forEach(btn => {
        btn.addEventListener('click', () => doMarket(btn.dataset.aid, 'buy', parseInt(btn.dataset.amount)));
    });
    list.querySelectorAll('.btn-sell').forEach(btn => {
        btn.addEventListener('click', () => {
            const amt = btn.dataset.amount === 'all' ? (USER_DATA.holdings[btn.dataset.aid] || 0) : parseInt(btn.dataset.amount);
            doMarket(btn.dataset.aid, 'sell', amt);
        });
    });
}

async function doMarket(aid, action, amount) {
    try {
        const r = await api('/api/market', { user_id: USER_ID, asset_id: aid, action, amount });
        toast(action === 'buy' ? `✅ Куплено за ${fmt(r.cost)}` : `💰 +${fmt(r.gain)} NEON`, 'success');
        await loadUser();
        renderMarket();
    } catch (e) { toast(e.message, 'error'); }
}

// ========== ARENA ==========
async function loadArena() {
    try {
        const d = await api('/api/arena/opponents', { user_id: USER_ID });
        const list = document.getElementById('arenaList');
        list.innerHTML = '';
        if (d.opponents.length === 0) {
            list.innerHTML = '<div style="text-align:center;color:#7aa8b8;padding:20px;">😴 Нет противников онлайн. Загляни позже.</div>';
            return;
        }
        d.opponents.forEach(o => {
            const card = document.createElement('div');
            card.className = 'arena-item';
            card.innerHTML = `
                <div class="arena-avatar">👤</div>
                <div class="arena-info">
                    <div class="arena-name">${o.first_name}</div>
                    <div class="arena-level">Ур. ${o.level} · ${fmt(o.balance)} NEON · ${o.wins}W/${o.losses}L</div>
                </div>
                <button class="arena-btn" data-oid="${o.user_id}">⚔️ Бой</button>
            `;
            list.appendChild(card);
        });
        list.querySelectorAll('.arena-btn').forEach(btn => {
            btn.addEventListener('click', () => doFight(btn.dataset.oid));
        });
    } catch (e) { toast(e.message, 'error'); }
}

async function doFight(oid) {
    try {
        const r = await api('/api/arena/fight', { user_id: USER_ID, opponent_id: parseInt(oid) });
        toast(r.win ? `🏆 Победа! +${r.change} NEON` : `💀 Поражение... ${r.change} NEON`, r.win ? 'success' : 'error');
        await loadUser();
        loadArena();
    } catch (e) { toast(e.message, 'error'); }
}

// ========== EXPEDITIONS ==========
function renderExpeditions() {
    const active = document.getElementById('expActive');
    const list = document.getElementById('expList');
    const exp = USER_DATA.active_expedition;

    if (exp) {
        active.style.display = 'block';
        active.innerHTML = `
            <div class="exp-active-title">${exp.emoji} ${exp.name}</div>
            <div class="exp-active-timer" id="expTimer">--:--</div>
            <div class="exp-active-reward">Награда: +${fmt(exp.reward)} NEON</div>
            <button class="exp-btn" id="expClaimBtn" style="margin-top:12px;width:100%;">ЗАБРАТЬ</button>
        `;
        startExpTimer(exp.end_time);
        document.getElementById('expClaimBtn').addEventListener('click', claimExpedition);
    } else {
        active.style.display = 'none';
    }

    list.innerHTML = '';
    USER_DATA.config.expeditions.forEach(e => {
        const can = USER_DATA.user.energy >= e.energy && !exp;
        const card = document.createElement('div');
        card.className = 'exp-card';
        card.innerHTML = `
            <div class="exp-icon">${e.emoji}</div>
            <div class="exp-info">
                <div class="exp-name">${e.name}</div>
                <div class="exp-desc">${Math.floor(e.duration/60)}мин · -${e.energy}⚡ · +${fmt(e.reward)} NEON</div>
            </div>
            <button class="exp-btn" data-eid="${e.id}" ${!can ? 'disabled' : ''}>СТАРТ</button>
        `;
        list.appendChild(card);
    });
    list.querySelectorAll('.exp-btn').forEach(btn => {
        btn.addEventListener('click', () => startExpedition(btn.dataset.eid));
    });
}

function startExpTimer(endTime) {
    if (expTimer) clearInterval(expTimer);
    const update = () => {
        const el = document.getElementById('expTimer');
        if (!el) { clearInterval(expTimer); return; }
        const left = Math.max(0, endTime - Math.floor(Date.now() / 1000));
        if (left <= 0) {
            el.textContent = '✅ Готово!';
            clearInterval(expTimer);
            return;
        }
        const m = Math.floor(left / 60);
        const s = left % 60;
        el.textContent = `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    };
    update();
    expTimer = setInterval(update, 1000);
}

async function startExpedition(eid) {
    try {
        await api('/api/expedition/start', { user_id: USER_ID, expedition_id: eid });
        toast('🚀 Экспедиция начата!', 'success');
        await loadUser();
        renderExpeditions();
    } catch (e) { toast(e.message, 'error'); }
}

async function claimExpedition() {
    try {
        const r = await api('/api/expedition/claim', { user_id: USER_ID });
        toast(`🎁 +${fmt(r.reward)} NEON`, 'success');
        await loadUser();
        renderExpeditions();
    } catch (e) { toast(e.message, 'error'); }
}

// ========== QUESTS ==========
async function loadQuests() {
    try {
        const d = await api('/api/quests', { user_id: USER_ID });
        const list = document.getElementById('questList');
        list.innerHTML = '';
        d.quests.forEach(q => {
            const done = q.progress >= q.target;
            const card = document.createElement('div');
            card.className = 'quest-card' + (done ? ' done' : '') + (q.claimed ? ' claimed' : '');
            card.innerHTML = `
                <div class="quest-info">
                    <div class="quest-name">${q.name}</div>
                    <div class="quest-desc">${q.desc}</div>
                    <div class="quest-progress">${q.progress}/${q.target} · Награда: ${q.reward}</div>
                </div>
                <button class="quest-btn" data-qid="${q.id}" ${!done || q.claimed ? 'disabled' : ''}>
                    ${q.claimed ? '✓' : done ? 'ЗАБРАТЬ' : 'В ПРОЦЕССЕ'}
                </button>
            `;
            list.appendChild(card);
        });
        list.querySelectorAll('.quest-btn').forEach(btn => {
            btn.addEventListener('click', () => claimQuest(btn.dataset.qid));
        });
    } catch (e) { toast(e.message, 'error'); }
}

async function claimQuest(qid) {
    try {
        const r = await api('/api/quest/claim', { user_id: USER_ID, quest_id: qid });
        toast(`🎁 +${r.reward} NEON`, 'success');
        await loadUser();
        loadQuests();
    } catch (e) { toast(e.message, 'error'); }
}

// ========== FRIENDS ==========
async function loadFriends() {
    try {
        const d = await api('/api/friends/list', { user_id: USER_ID });
        const list = document.getElementById('friendList');
        if (d.friends.length === 0) {
            list.innerHTML = '<div style="text-align:center;color:#7aa8b8;padding:20px;">😔 Пока нет друзей. Добавь по ID!</div>';
            return;
        }
        list.innerHTML = '';
        d.friends.forEach(f => {
            const card = document.createElement('div');
            card.className = 'friend-card';
            card.innerHTML = `
                <div class="friend-avatar">👤</div>
                <div class="friend-info">
                    <div class="friend-name">${f.first_name}</div>
                    <div class="friend-stats">Ур. ${f.level} · ${fmt(f.balance)} NEON</div>
                </div>
            `;
            list.appendChild(card);
        });
    } catch (e) { toast(e.message, 'error'); }
}

// ========== CLAN ==========
async function loadClan() {
    try {
        const d = await api('/api/clan/my', { user_id: USER_ID });
        const c = document.getElementById('clanContent');
        c.innerHTML = `
            <div class="clan-info">
                <div class="clan-name">🏰 ${d.clan.name}</div>
                <div class="clan-meta">Участников: ${d.members.length}</div>
            </div>
            <h3 style="margin:12px 0 8px;color:#00ffff;font-size:14px;letter-spacing:1px;">УЧАСТНИКИ</h3>
            ${d.members.map(m => `
                <div class="clan-member">
                    <span>${m.role === 'owner' ? '👑' : '👤'}</span>
                    <span style="flex:1;color:#e0ffff;font-weight:700;">${m.first_name}</span>
                    <span style="color:#7aa8b8;">Ур. ${m.level}</span>
                </div>
            `).join('')}
            <button class="btn-primary" style="margin-top:16px;background:linear-gradient(135deg,#ff4444,#aa0000);color:#fff;" id="clanLeaveBtn">ПОКИНУТЬ КЛАН</button>
        `;
        document.getElementById('clanLeaveBtn').addEventListener('click', async () => {
            try {
                await api('/api/clan/leave', { user_id: USER_ID });
                toast('🚪 Ты вышел из клана', 'success');
                await loadUser();
                loadClan();
            } catch (e) { toast(e.message, 'error'); }
        });
    } catch (e) {
        // Не в клане
        const c = document.getElementById('clanContent');
        c.innerHTML = `
            <p class="view-desc">Ты без клана. Создай свой за 10 000 NEON или вступи в существующий.</p>
            <div class="clan-create">
                <input id="clanNameInput" placeholder="Название клана (3-20)" maxlength="20" />
                <button id="clanCreateBtn">Создать</button>
            </div>
            <div id="clanListContainer"></div>
        `;
        document.getElementById('clanCreateBtn').addEventListener('click', async () => {
            const name = document.getElementById('clanNameInput').value.trim();
            if (!name) return;
            try {
                await api('/api/clan/create', { user_id: USER_ID, name });
                toast('🏰 Клан создан!', 'success');
                await loadUser();
                loadClan();
            } catch (e) { toast(e.message, 'error'); }
        });
        // Список кланов
        try {
            const d = await api('/api/clan/list', { user_id: USER_ID });
            const cont = document.getElementById('clanListContainer');
            cont.innerHTML = '<h3 style="margin:12px 0 8px;color:#ff00ff;font-size:14px;letter-spacing:1px;">ДОСТУПНЫЕ КЛАНЫ</h3>';
            if (d.clans.length === 0) {
                cont.innerHTML += '<div style="text-align:center;color:#7aa8b8;padding:10px;">Кланов пока нет</div>';
            }
            d.clans.forEach(cl => {
                const div = document.createElement('div');
                div.className = 'clan-member';
                div.innerHTML = `
                    <span>🏰</span>
                    <span style="flex:1;color:#e0ffff;font-weight:700;">${cl.name}</span>
                    <span style="color:#7aa8b8;">${cl.members}👥</span>
                    <button style="padding:6px 12px;background:#00ff88;border:none;border-radius:8px;color:#000;font-weight:700;cursor:pointer;" data-clan="${cl.id}">Вступить</button>
                `;
                div.querySelector('button').addEventListener('click', async () => {
                    try {
                        await api('/api/clan/join', { user_id: USER_ID, clan_id: cl.id });
                        toast('✅ Вступил в клан!', 'success');
                        await loadUser();
                        loadClan();
                    } catch (e) { toast(e.message, 'error'); }
                });
                cont.appendChild(div);
            });
        } catch (e) { }
    }
}

// ========== CHAT ==========
async function loadChat() {
    try {
        const d = await api('/api/chat/messages', { user_id: USER_ID });
        const cont = document.getElementById('chatMessages');
        cont.innerHTML = '';
        if (d.messages.length === 0) {
            cont.innerHTML = '<div style="text-align:center;color:#7aa8b8;padding:20px;">Сообщений пока нет</div>';
            return;
        }
        d.messages.forEach(m => {
            const div = document.createElement('div');
            div.className = 'chat-msg';
            div.innerHTML = `
                <div class="chat-author">${m.first_name}</div>
                <div>${escapeHtml(m.text)}</div>
            `;
            cont.appendChild(div);
        });
        cont.scrollTop = cont.scrollHeight;
    } catch (e) { toast(e.message, 'error'); }
}

function escapeHtml(s) {
    return s.replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
}

async function sendChat() {
    const inp = document.getElementById('chatInput');
    const text = inp.value.trim();
    if (!text) return;
    try {
        await api('/api/chat/send', { user_id: USER_ID, text });
        inp.value = '';
        loadChat();
    } catch (e) { toast(e.message, 'error'); }
}

// ========== STATS ==========
async function loadStats() {
    try {
        const d = await api('/api/top', { mode: currentTopMode });
        const cont = document.getElementById('topList');
        cont.innerHTML = '';
        d.top.forEach((u, i) => {
            const div = document.createElement('div');
            div.className = 'top-item';
            const medal = i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : `#${i + 1}`;
            div.innerHTML = `
                <div class="top-rank">${medal}</div>
                <div class="top-name">${u.first_name || 'Игрок'}</div>
                <div class="top-value">${currentTopMode === 'balance' ? fmt(u.balance) + ' NEON' : u.wins + ' побед'}</div>
            `;
            cont.appendChild(div);
        });
    } catch (e) { toast(e.message, 'error'); }
}

// ========== HANDLERS ==========
function setupHandlers() {
    // Daily
    document.getElementById('dailyBtn')?.addEventListener('click', async () => {
        try {
            const r = await api('/api/daily', { user_id: USER_ID });
            toast(`🎁 +${r.reward} NEON`, 'success');
            await loadUser();
            renderHome();
        } catch (e) { toast(e.message, 'error'); }
    });

    // Friends add
    document.getElementById('friendAddBtn')?.addEventListener('click', async () => {
        const inp = document.getElementById('friendIdInput');
        const fid = parseInt(inp.value);
        if (!fid) return;
        try {
            await api('/api/friends/add', { user_id: USER_ID, friend_id: fid });
            toast('✅ Друг добавлен!', 'success');
            inp.value = '';
            loadFriends();
        } catch (e) { toast(e.message, 'error'); }
    });

    // Chat
    document.getElementById('chatSendBtn')?.addEventListener('click', sendChat);
    document.getElementById('chatInput')?.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendChat();
    });

    // Stats tabs
    document.querySelectorAll('.stats-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.stats-tab').forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            currentTopMode = tab.dataset.mode;
            loadStats();
        });
    });
}

// ========== TICKER ==========
function startTicker() {
    if (tickInterval) clearInterval(tickInterval);
    tickInterval = setInterval(async () => {
        // Обновляем данные каждые 10 сек
        try {
            await loadUser();
        } catch (e) { }
    }, 10000);
}

// ========== GO ==========
document.addEventListener('DOMContentLoaded', init);