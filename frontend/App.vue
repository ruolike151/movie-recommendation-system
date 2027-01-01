<script setup>
import { ref, computed, onMounted } from "vue";
import { genres, demo, key, request } from "./api";
import Art from "./Art.vue";
const nav = {
  home: "首页",
  movies: "电影库",
  rec: "为你推荐",
  fav: "我的收藏",
  stats: "数据看板",
};
const route = ref(""),
  user = ref(),
  data = ref(),
  error = ref(""),
  busy = ref(false),
  note = ref("");
const page = ref(1),
  search = ref(""),
  genre = ref(""),
  username = ref(""),
  password = ref(""),
  prefs = ref([]),
  hover = ref(0);
let back = "rec",
  version = 0;
function go(r) {
  if (location.hash === "#" + r) load();
  else location.hash = r;
}
function logout() {
  username.value = password.value = search.value = genre.value = "";
  prefs.value = [];
  back = "rec";
  delete sessionStorage[key];
  user.value = null;
  go("home");
}
function fail(e) {
  if (e.status === 401 && sessionStorage[key]) {
    back = route.value;
    delete sessionStorage[key];
    user.value = null;
    go("login");
    return;
  }
  error.value =
    e.message === "Failed to fetch" ? "连接失败，请检查服务" : e.message;
}
async function load(reset = true) {
  const v = ++version;
  const r = (route.value = location.hash.slice(1) || "home");
  if (reset) page.value = 1;
  data.value = null;
  error.value = note.value = "";
  hover.value = 0;
  window.scrollTo(0, 0);
  try {
    if (sessionStorage[key] && !user.value) {
      const me = await request("/auth/me");
      if (v !== version) return;
      user.value = me;
    }
    if (["fav", "rec"].includes(r) && !user.value) {
      back = r;
      return go("login");
    }
    let result = {};
    if (["home", "movies", "fav"].includes(r)) {
      const q = new URLSearchParams({ page: page.value, pageSize: 12 });
      if (r === "movies") {
        if (search.value.trim()) q.set("keyword", search.value.trim());
        if (genre.value) q.set("genre", genre.value);
      }
      result = await request(
        (r === "fav" ? "/me/favorites" : "/movies") + "?" + q,
      );
    } else if (/^film\/\d+$/.test(r))
      result = await request("/movies/" + r.split("/")[1]);
    else if (r === "rec") result = await request("/recommendations?size=10");
    else if (r === "stats") {
      const [a, b, c] = await Promise.all(
        ["rating-distribution", "genre-popularity", "model-metrics"].map((x) =>
          request("/dashboard/" + x).catch((e) => {
            if (e.status === 401) throw e;
            return {};
          }),
        ),
      );
      result = {
        buckets: a.buckets,
        total: a.total,
        genres: b.genres,
        metrics: c.metrics,
      };
    } else if (!["login", "register"].includes(r)) return go("home");
    if (v === version) data.value = result;
  } catch (e) {
    if (v === version) fail(e);
  }
}
onMounted(() => {
  window.onhashchange = () => load();
  load();
});
async function submit(action) {
  if (busy.value) return;
  busy.value = true;
  error.value = note.value = "";
  const v = version;
  try {
    if (action === "auth") {
      const credentials = {
        username: username.value.trim().toLowerCase(),
        password: password.value,
      };
      if (route.value === "register")
        await request("/auth/register", "POST", {
          ...credentials,
          preferredGenres: prefs.value,
        });
      const res = await request("/auth/login", "POST", credentials);
      if (v !== version) return;
      sessionStorage[key] = res.token;
      password.value = "";
      prefs.value = [];
      user.value = null;
      go(back);
      back = "rec";
    } else {
      if (!user.value) {
        back = route.value;
        return go("login");
      }
      const f = data.value,
        path = "/movies/" + f.itemId;
      if (action === "fav") {
        const res = await request(
          path + "/favorite",
          f.isFavorited ? "DELETE" : "PUT",
        );
        f.isFavorited = res.isFavorited;
      } else {
        await request(path + "/rating", "PUT", { rating: action });
        f.myRating = action;
        if (v !== version) return;
        note.value = "评分已保存，正在刷新推荐…";
        try {
          await request("/recommendations?size=10");
          if (v === version) note.value = "评分已保存，推荐已刷新";
        } catch (e) {
          if (v === version) {
            note.value = "评分已保存，推荐刷新失败";
            fail(e);
          }
        }
      }
    }
  } catch (e) {
    if (v === version) fail(e);
  } finally {
    busy.value = false;
  }
}
const metricMax = computed(() => {
  const values = (data.value?.metrics || []).flatMap((m) => [
    m.precisionAt10,
    m.recallAt10,
  ]);
  return Math.ceil(Math.max(0.1, ...values) * 10) / 10;
});
const width = (n, list) =>
  (100 * n) / Math.max(1, ...list.map((x) => x.count)) + "%";
</script>
<template>
  <header>
    <div class="wrap bar">
      <a class="brand" href="#home">◒ 映屿</a>
      <nav>
        <a
          v-for="(name, id) in nav"
          :href="'#' + id"
          :class="{ on: id === route }"
          >{{ name }}</a
        >
      </nav>
      <small v-if="demo">示例模式</small
      ><button v-if="user" @click="logout">{{ user.username }} · 退出</button
      ><a v-else class="btn" href="#login">登录</a>
    </div>
  </header>
  <main class="wrap">
    <p v-if="error" role="alert">
      {{ error }} <button v-if="!data" @click="load(false)">重试</button>
    </p>
    <p v-if="!data && !error">加载中…</p>
    <template v-if="data">
      <template v-if="['home', 'movies', 'fav'].includes(route)">
        <section v-if="route === 'home'" class="hero">
          <Art :id="7" wide />
          <div>
            <label>ISLE CINEMA　 /　映屿电影</label>
            <h1>今晚，看点什么？</h1>
            <p>从一颗星开始，找到下一部喜欢的电影。</p>
            <a class="btn" href="#rec">为你推荐　↗</a>　<a href="#movies"
              >浏览电影库 →</a
            >
          </div>
        </section>
        <div class="row">
          <h2>{{ route === "home" ? "探索电影" : nav[route] }}</h2>
          <a v-if="route === 'home'" href="#movies">查看全部 →</a
          ><span v-else>共 {{ data.total }} 部</span>
        </div>
        <form
          v-if="route === 'movies'"
          class="filters"
          @submit.prevent="load()"
        >
          <input
            aria-label="搜索片名"
            placeholder="搜索英文片名…"
            v-model="search"
          /><select aria-label="类型" v-model="genre" @change="load()">
            <option value="">全部类型</option>
            <option v-for="g in genres">{{ g }}</option></select
          ><button class="btn">搜索</button>
        </form>
        <p v-if="!data.items.length">
          {{
            route === "fav"
              ? "还没有收藏，去电影库挑一部吧。"
              : "没有找到电影，试试其他关键词或类型。"
          }}
        </p>
        <div class="grid">
          <a v-for="f in data.items" :key="f.itemId" :href="'#film/' + f.itemId"
            ><Art :id="f.itemId" :title="f.title" /><strong>{{
              f.title
            }}</strong
            ><small
              >{{ f.releaseDate?.slice(0, 4) }}　{{
                f.genres.join(" / ")
              }}</small
            ></a
          >
        </div>
        <div class="pager" v-if="route !== 'home' && data.total > 12">
          <button
            :disabled="page === 1"
            @click="
              page--;
              load(false);
            "
          >
            上一页
          </button>
          {{ page }} / {{ Math.ceil(data.total / 12) }}
          <button
            :disabled="page * 12 >= data.total"
            @click="
              page++;
              load(false);
            "
          >
            下一页
          </button>
        </div>
      </template>
      <section v-else-if="route.startsWith('film/')" class="detail panel">
        <Art :id="data.itemId" :title="data.title" />
        <div>
          <a href="#movies">← 电影库</a>
          <h1>{{ data.title }}</h1>
          <p>
            {{ data.releaseDate || "上映时间未知" }}　{{
              data.genres.join(" / ")
            }}
          </p>
          <hr />
          我的评分　{{ data.myRating ? data.myRating + " 星" : "尚未评分" }}
          <div class="stars" @mouseleave="hover = 0">
            <button
              v-for="n in 5"
              :aria-label="n + '星'"
              :disabled="busy"
              @mouseenter="hover = n"
              :class="{ lit: n <= (hover || data.myRating) }"
              @click="submit(n)"
            >
              ★
            </button>
          </div>
          <p role="status">{{ note }}</p>
          <button :disabled="busy" @click="submit('fav')">
            {{
              data.isFavorited ? "♥ 已收藏 · 取消" : "♡ 收藏电影"
            }}</button>　<a class="btn" href="#rec">查看推荐 →</a>
        </div>
      </section>
      <section v-else-if="route === 'rec'">
        <div class="row">
          <h2>
            为你推荐 <small>TOP 10　/　{{ data.algo }}</small>
          </h2>
          <button @click="load()">刷新推荐 ↻</button>
        </div>
        <p v-if="!data.items.length">暂无推荐，去电影库看看吧。</p>
        <div class="recs">
          <a
            class="panel"
            v-for="(f, i) in data.items"
            :href="'#film/' + f.itemId"
            ><b>{{ String(i + 1).padStart(2, "0") }}</b>
            <div>
              <strong>{{ f.title }}</strong><small>{{ f.reason }}</small>
            </div>
            <em>匹配度 {{ Math.round(f.score * 100) }}%</em></a
          >
        </div>
      </section>
      <section v-else-if="route === 'stats'">
        <div class="row">
          <h2>数据看板</h2>
          <button @click="load()">刷新数据 ↻</button>
        </div>
        <div class="recs">
          <article
            class="panel"
            v-for="(list, i) in [data.buckets, data.genres]"
          >
            <h3>{{ i ? "类型热度" : "评分分布" }}</h3>
            <p>
              {{
                i
                  ? "多类型影片的评分分别计入各类型"
                  : "评分记录 · " + (data.total ?? "—") + " 条"
              }}
            </p>
            <p v-if="!list?.length">暂无数据</p>
            <div :class="{ genres: i }">
              <div class="chart" v-for="x in list">
                {{ i ? x.genre : x.rating + " ★" }}
                <div><i :style="{ width: width(x.count, list) }" /></div>
                {{ x.count }}
              </div>
            </div>
          </article>
        </div>
        <article class="panel">
          <h3>模型效果对比</h3>
          <p>
            Precision@10 · 前十条中相关影片的占比　　 Recall@10 ·
            相关影片中被前十条命中的占比
          </p>
          <p v-if="!data.metrics">模型指标加载失败，请刷新数据重试。</p>
          <p v-else-if="!data.metrics.length">
            暂无实测指标 · 等待 ItemCF、SVD 评估结果。
          </p>
          <small v-if="data.metrics?.length"
            >统一刻度 0 – {{ metricMax }} · 数值来自离线评估</small
          ><template v-for="m in data.metrics"
            ><strong>{{ m.algo }}</strong>
            <div
              class="chart"
              v-for="(n, j) in [m.precisionAt10, m.recallAt10]"
            >
              {{ j ? "Recall@10" : "Precision@10" }}
              <div>
                <i
                  :style="{
                    width: (n / metricMax) * 100 + '%',
                    background: j ? '#dc744b' : '',
                  }"
                />
              </div>
              {{ n }}
            </div></template
          >
        </article>
      </section>
      <form class="panel auth" v-else @submit.prevent="submit('auth')">
        <label>ISLE CINEMA</label>
        <h2>{{ route === "login" ? "欢迎回来" : "创建账号" }}</h2>
        <p v-if="demo">本标签页临时演示，请先注册并使用虚构密码。</p>
        <input
          required
          pattern="[A-Za-z0-9_]{3,20}"
          placeholder="用户名（3–20 位字母、数字或下划线）"
          v-model.trim="username"
          autocomplete="username"
        />
        <input
          required
          type="password"
          minlength="6"
          maxlength="64"
          placeholder="密码（6–64 位）"
          v-model="password"
          :autocomplete="
            route === 'login' ? 'current-password' : 'new-password'
          "
        />
        <template v-if="route === 'register'"
          ><p>喜欢的类型 · 可多选或跳过</p>
          <button
            type="button"
            v-for="g in genres"
            :class="{ btn: prefs.includes(g) }"
            @click="
              prefs = prefs.includes(g)
                ? prefs.filter((x) => x !== g)
                : [...prefs, g]
            "
          >
            {{ g }}
          </button></template
        >
        <button class="btn full" :disabled="busy">
          {{ route === "login" ? "登录" : "注册并登录" }}</button><a
          :href="route === 'login' ? '#register' : '#login'"
          >{{
            route === "login" ? "还没有账号？立即注册" : "已有账号？登录"
          }}</a
        >
      </form>
    </template>
  </main>
</template>
