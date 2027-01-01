<script setup>
defineProps({ id: Number, title: String, wide: Boolean });
const palettes = [
  "#eba56c #ab4337 #481f31",
  "#85bcc1 #256673 #102f40",
  "#e6afaf #ab596b #462e50",
  "#edc08d #bd693c #42352d",
  "#b2b2da #676498 #242947",
  "#90bea6 #387066 #123e42",
  "#e89674 #954237 #362439",
  "#75b7b4 #28646b #10383d",
].map((x) => x.split(" "));
</script>
<template>
  <div
    class="art"
    :style="{
      '--sky': palettes[id % 8][0],
      '--hill': palettes[id % 8][1],
      '--ink': palettes[id % 8][2],
    }"
  >
    <svg
      viewBox="0 0 300 400"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
    >
      <circle
        v-for="n in 35"
        :cx="(n * n * 17 + id) % 300"
        :cy="(n * 37) % 248"
        :r="(n % 3) * 0.52"
        fill="ivory"
      />
      <g
        :transform="
          'translate(' +
          (wide ? 166 : 65 + ((id * 57) % 165)) +
          ' ' +
          (wide ? 185 : 135 + ((id * 27) % 75)) +
          ')'
        "
      >
        <circle r="64" fill="#ffda91" />
        <circle
          v-for="n in 3"
          :r="70 + n * 8"
          fill="none"
          stroke="#fff5d8"
          opacity=".45"
          stroke-width=".6"
        />
      </g>
      <g :transform="id % 2 ? '' : 'translate(300 0) scale(-1 1)'">
        <path
          :d="
            'M0 220 L55 ' +
            (150 + ((id * 13) % 68)) +
            ' 95 212 127 200 179 230 242 181 300 210 V400 H0Z'
          "
          fill="var(--hill)"
        />
        <path
          d="M0 210L39 226 62 221 138 246 210 229 255 202 300 192V400H0Z"
          fill="var(--ink)"
        />
        <path d="M0 249H300V400H0Z" fill="var(--sky)" opacity=".45" />
        <path
          v-for="n in 23"
          :d="
            'M' +
            (158 + Math.sin(n * 3) * n - n * 0.8) +
            ' ' +
            (249 + n * 3) +
            'h' +
            (12 + n * 1.5)
          "
          stroke="#ffdc9c"
          opacity=".8"
        />
        <path
          d="M0 258L60 273 95 300 180 322 300 294V400H0Z"
          fill="var(--ink)"
        />
        <path d="M0 294Q170 359 300 244V400H0Z" opacity=".42" />
      </g></svg
    ><span v-if="title">{{ title }}</span>
  </div>
</template>
