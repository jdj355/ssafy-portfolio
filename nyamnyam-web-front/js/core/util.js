/** 자주 쓰는 작은 함수들 */
const U = {
  $(sel, root = document) { return root.querySelector(sel); },
  $$(sel, root = document) { return [...root.querySelectorAll(sel)]; },

  esc(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
    }[c]));
  },

  // 숫자 표시 (천 단위 콤마, 소수 자릿수)
  num(n, digits = 0) {
    return Number(n || 0).toLocaleString('ko-KR', {
      maximumFractionDigits: digits,
      minimumFractionDigits: digits,
    });
  },

  round1(n) { return Math.round((Number(n) || 0) * 10) / 10; },

  dateStr(d) {
    const z = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
  },
  today() { return U.dateStr(new Date()); },
  addDays(str, n) {
    const d = new Date(`${str}T00:00:00`);
    d.setDate(d.getDate() + n);
    return U.dateStr(d);
  },
  // "10월 2일 (금)"
  prettyDate(str, withYear = false) {
    const d = new Date(`${str}T00:00:00`);
    const w = '일월화수목금토'[d.getDay()];
    const y = withYear ? `${d.getFullYear()}년 ` : '';
    return `${y}${d.getMonth() + 1}월 ${d.getDate()}일 (${w})`;
  },
  // ISO 시간 → "2026.10.02 13:40"
  stamp(iso) {
    if (!iso) return '';
    const d = new Date(iso);
    const z = (n) => String(n).padStart(2, '0');
    return `${d.getFullYear()}.${z(d.getMonth() + 1)}.${z(d.getDate())} ${z(d.getHours())}:${z(d.getMinutes())}`;
  },
  // 오늘이면 "13:40", 아니면 "10.01"
  shortStamp(iso) {
    const d = new Date(iso);
    const z = (n) => String(n).padStart(2, '0');
    if (U.dateStr(d) === U.today()) return `${z(d.getHours())}:${z(d.getMinutes())}`;
    return `${z(d.getMonth() + 1)}.${z(d.getDate())}`;
  },
  daysBetween(from, to) {
    const a = new Date(`${from}T00:00:00`);
    const b = new Date(`${to}T00:00:00`);
    return Math.round((b - a) / 86400000) + 1;
  },

  param(key) { return new URLSearchParams(location.search).get(key); },

  // 이미지 파일을 줄여서 dataURL 로 (LocalStorage 용량 아끼기)
  resizeImage(file, maxSize = 640) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onerror = reject;
      reader.onload = () => {
        const img = new Image();
        img.onerror = reject;
        img.onload = () => {
          const scale = Math.min(1, maxSize / Math.max(img.width, img.height));
          const canvas = document.createElement('canvas');
          canvas.width = Math.round(img.width * scale);
          canvas.height = Math.round(img.height * scale);
          canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
          resolve(canvas.toDataURL('image/jpeg', 0.82));
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  },
};
