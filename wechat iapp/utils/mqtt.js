// utils/mqtt.js —— 巴法云 MQTT over WebSocket
// 地址：wss://bemfa.com:9504/wss
// 认证：ClientID = 私钥，Username/Password 都填私钥
// 收发：统一用普通 Topic（不带 /set！同 UID 下 /set 不会推给本 UID 的其他连接）

const WS_URL = "wss://bemfa.com:9504/wss";
const UID = "输入自己的密钥";  // 例如 "1234567890abcdef"
const TOPIC = "PlantDataControl";

function createMqtt({ onData, onStatus }) {
  let socket = null;
  let connected = false;
  let reconnectTimer = null;
  let pingTimer = null;
  let packetId = 1;

  // ===== MQTT 报文编码 =====
  function encodeString(str) {
    const bytes = [];
    for (let i = 0; i < str.length; i++) {
      bytes.push(str.charCodeAt(i) & 0xff);
    }
    return { len: bytes.length, bytes };
  }

  function encodeRemainingLength(len) {
    const out = [];
    do {
      let b = len % 128;
      len = Math.floor(len / 128);
      if (len > 0) b |= 0x80;
      out.push(b);
    } while (len > 0);
    return out;
  }

  function buildConnect(clientId) {
    const cid = encodeString(clientId);
    let vh = [0x00, 0x04, 0x4d, 0x51, 0x54, 0x54, 0x04, 0x02, 0x00, 0x3c];
    // 清理 session=0x02, keepalive=60
    const payload = [(cid.len >> 8) & 0xff, cid.len & 0xff].concat(cid.bytes);
    const body = vh.concat(payload);
    return new Uint8Array([0x10].concat(encodeRemainingLength(body.length), body));
  }

  function buildSubscribe(topic, pid) {
    const t = encodeString(topic);
    const body = [pid >> 8, pid & 0xff, (t.len >> 8) & 0xff, t.len & 0xff]
      .concat(t.bytes).concat([0x00]);
    return new Uint8Array([0x82].concat(encodeRemainingLength(body.length), body));
  }

  function buildPublish(topic, message) {
    const t = encodeString(topic);
    const m = encodeString(message);
    const body = [(t.len >> 8) & 0xff, t.len & 0xff]
      .concat(t.bytes).concat(m.bytes);
    return new Uint8Array([0x30].concat(encodeRemainingLength(body.length), body));
  }

  function buildPing() {
    return new Uint8Array([0xc0, 0x00]);
  }

    // ===== 解码（只处理 CONNACK / PUBLISH）=====
    function parse(buffer) {
      const data = new Uint8Array(buffer);
      if (data.length < 2) return null;
      const type = (data[0] >> 4) & 0x0f;
  
      // 解析剩余长度
      let i = 1, mult = 1, rem = 0, b;
      do {
        b = data[i++];
        rem += (b & 0x7f) * mult;
        mult *= 128;
      } while (b & 0x80);
  
      if (type === 2) {
        return { type: "connack", code: data[i + 1] || 0 };
      }
  
      if (type === 3) {
        // PUBLISH
        const qos = (data[0] >> 1) & 0x03;
        const tlen = (data[i] << 8) | data[i + 1];
        i += 2;
  
        // 小心：如果 QOS > 0，还有 packet id（但巴法云一般 QoS 0）
        if (qos > 0) i += 2;
  
        const topic = new TextDecoder().decode(data.slice(i, i + tlen));
        i += tlen;
  
        // 关键修复：payload 从 i 到报文末尾
        const payload = new TextDecoder().decode(data.slice(i));
        return { type: "publish", topic, payload };
      }
  
      return { type };
    }

  function toArrayBuffer(u8) {
    return u8.buffer.slice(u8.byteOffset, u8.byteOffset + u8.byteLength);
  }

  // ===== 连接 =====
  function connect() {
    onStatus("connecting");
    socket = wx.connectSocket({ url: WS_URL });

    socket.onOpen(() => {
      console.log("WS 已打开，发送 CONNECT");
      socket.send({ data: toArrayBuffer(buildConnect(UID)) });
    });

    socket.onMessage((res) => {
      const pkt = parse(res.data);
      if (!pkt) return;

      if (pkt.type === "connack") {
        console.log("CONNACK code=", pkt.code);
        if (pkt.code === 0) {
          connected = true;
          onStatus("connected");
          // 订阅数据主题
          socket.send({ data: toArrayBuffer(buildSubscribe(TOPIC, packetId++)) });
          // 心跳
          if (pingTimer) clearInterval(pingTimer);
          pingTimer = setInterval(() => {
            if (socket && connected) socket.send({ data: toArrayBuffer(buildPing()) });
          }, 30000);
        } else {
          onStatus("error");
        }
      } else if (pkt.type === "publish") {
        onData(pkt.payload);
      }
    });

    socket.onClose(() => {
      console.log("WS 关闭");
      connected = false;
      onStatus("disconnected");
      if (pingTimer) clearInterval(pingTimer);
      clearTimeout(reconnectTimer);
      reconnectTimer = setTimeout(connect, 5000);
    });

    socket.onError((e) => {
      console.error("WS 错误", e);
      onStatus("error");
    });
  }

  // ===== 发命令（Topic 加 /set）=====
  function sendCommand(cmd) {
    if (!socket || !connected) return false;
    console.log("发送命令:", cmd);
    // 注意：不能用 TOPIC + "/set"（同 UID 下 /set 不会推送给本 UID 的其他连接）
    socket.send({ data: toArrayBuffer(buildPublish(TOPIC, cmd)) });
    return true;
  }

  function disconnect() {
    if (pingTimer) clearInterval(pingTimer);
    clearTimeout(reconnectTimer);
    if (socket) socket.close();
    connected = false;
  }

  connect();
  return { sendCommand, disconnect, isConnected: () => connected };
}

module.exports = { createMqtt };