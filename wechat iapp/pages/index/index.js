const { createMqtt } = require('../../utils/mqtt');

const API_BASE = "https://apis.bemfa.com/va";
const UID = "输入自己的密钥";  // 例如 "1234567890abcdef"
const TOPIC = "PlantDataControl";

const POLL_MS = 2000;      // 数据轮询间隔
const STALE_MS = 12000;    // 超过这个时间没收到数据，判定为"数据延迟"

const PLANT_MAP = {
  healthy: { text: "健康", cls: "healthy" },
  wilting: { text: "萎蔫", cls: "wilting" },
  yellowing: { text: "发黄", cls: "yellowing" },
  dark: { text: "缺光", cls: "dark" },
  unknown: { text: "未知", cls: "unknown" }
};

function nowStr(d) {
  const p = (n) => (n < 10 ? "0" + n : "" + n);
  return p(d.getHours()) + ":" + p(d.getMinutes()) + ":" + p(d.getSeconds());
}

Page({
  data: {
    connected: false,   // WebSocket 连接状态
    stale: true,        // 数据是否延迟
    temp: "--",
    humid: "--",
    soil: "--",
    light: "--",
    plantText: "未知",
    plantClass: "unknown",
    ledOn: false,       // 补光灯当前状态（来自开发板上报）
    pumpOn: false,      // 水泵当前状态（来自开发板上报）
    lastUpdate: "--:--:--"
  },

  onLoad() {
    this.lastPacketAt = 0;

    this.initMqtt();

    // 数据：HTTP 轮询（最稳，WebSocket 断了也能拿到）
    this.pollData();
    this.pollTimer = setInterval(() => this.pollData(), POLL_MS);

    // 状态：定时检查数据是否延迟
    this.staleTimer = setInterval(() => this.checkStale(), POLL_MS);
  },

  initMqtt() {
    this.mqtt = createMqtt({
      onData: (payload) => this.handleData(payload),
      onStatus: (status) => {
        this.setData({ connected: status === "connected" });
      }
    });
  },

  // ---------- 拉数据 ----------
  pollData() {
    wx.request({
      url: API_BASE + "/getmsg",
      method: "GET",
      data: {
        uid: UID,
        topic: TOPIC,
        type: 1,
        msgid: 0
      },
      success: (res) => {
        if (!res.data || res.data.code !== 0) {
          return;
        }
        const list = res.data.data;
        if (!list || list.length === 0) {
          return;
        }
        this.handleData(list[0].msg);
      },
      fail: (err) => {
        console.error("[poll] 失败", err);
      }
    });
  },

  // ---------- 解析并更新界面 ----------
  handleData(raw) {
    let payload = null;
    try {
      payload = typeof raw === "string" ? JSON.parse(raw) : raw;
    } catch (e) {
      return;   // 命令消息（如 ledon）解析失败，直接忽略
    }
    if (!payload || typeof payload !== "object" || payload.type !== "data") {
      return;
    }

    const plant = PLANT_MAP[payload.plant] || PLANT_MAP.unknown;

    this.lastPacketAt = Date.now();

    this.setData({
      temp: payload.temp,
      humid: payload.humid,
      soil: payload.soil,
      light: payload.light,
      plantText: plant.text,
      plantClass: plant.cls,
      ledOn: !!payload.led,
      pumpOn: !!payload.pump,
      lastUpdate: nowStr(new Date()),
      stale: false
    });
  },

  checkStale() {
    const age = Date.now() - this.lastPacketAt;
    const stale = age > STALE_MS;
    if (stale !== this.data.stale) {
      this.setData({ stale });
    }
  },

  // ---------- 控制 ----------
  onLedOn() {
    this.sendCmd("ledon", "led", true);
  },

  onLedOff() {
    this.sendCmd("ledoff", "led", false);
  },

  onPumpOn() {
    this.sendCmd("pumpon", "pump", true);
  },

  onPumpOff() {
    this.sendCmd("pumpoff", "pump", false);
  },

  sendCmd(cmd, target, enable) {
    const ok = this.mqtt && this.mqtt.sendCommand(cmd);
    if (!ok) {
      wx.showToast({ title: "未连接，发送失败", icon: "none" });
      return;
    }

    // 乐观更新：先给用户反馈，2 秒内会用开发板真实状态覆盖
    if (target === "led") {
      this.setData({ ledOn: enable });
    } else {
      this.setData({ pumpOn: enable });
    }

    wx.showToast({ title: "已发送", icon: "none" });
  },

  onUnload() {
    if (this.pollTimer) clearInterval(this.pollTimer);
    if (this.staleTimer) clearInterval(this.staleTimer);
    if (this.mqtt) this.mqtt.disconnect();
  }
});
