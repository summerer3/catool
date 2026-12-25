// =============================================================
// UFO 逗猫玩具 - 主程序
// 硬件: Arduino Nano + PCA9685 (通道 0~5 接 6 个 SG90) + WS2812 12 灯圆环 (D6)
// 需要库 (Arduino IDE -> 工具 -> 管理库):
//   Adafruit PWM Servo Driver Library
//   Adafruit NeoPixel
//
// 行为:
//   开机自检: 6 个口按顺序各伸缩一次
//   玩耍 PLAY_MIN 分钟: 随机口随机动作 (快弹 / 慢慢挑逗 / 假动作), 每次换颜色
//   休息 REST_MIN 分钟: 舵机断电不动, 灯光慢呼吸; 然后再开始玩
// =============================================================
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <Adafruit_NeoPixel.h>

#define REVERSE 0            // 舵机转向, 与校准程序保持一致
#define PLAY_MIN 10          // 每轮玩多少分钟
#define REST_MIN 20          // 每轮休息多少分钟
#define LED_PIN 6
#define LED_COUNT 12
#define LED_BRIGHT 60        // 0~255, 太亮会吓到猫

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver();
Adafruit_NeoPixel ring(LED_COUNT, LED_PIN, NEO_GRB + NEO_KHZ800);

const int N_MOUTH = 6;
const int IN_ANGLE  = REVERSE ? 5 : 175;
const int OUT_ANGLE = REVERSE ? 175 : 5;

int cur[N_MOUTH];
int lastMouth = -1;

uint16_t angleToTicks(int angle) {
  float us = 500.0 + angle / 180.0 * 1900.0;
  return (uint16_t)(us / 20000.0 * 4096.0);
}

void setAngle(int ch, int angle) {
  pwm.setPWM(ch, 0, angleToTicks(angle));
  cur[ch] = angle;
}

void release(int ch) { pwm.setPWM(ch, 0, 4096); }   // 断开信号, 舵机不再出力 (安静省电)

// 伸出比例 0.0 (缩回) ~ 1.0 (全伸出) -> 舵机角度
int extendTo(float f) { return IN_ANGLE + (int)((OUT_ANGLE - IN_ANGLE) * f); }

void moveTo(int ch, int target, int msPerDeg) {
  while (cur[ch] != target) {
    setAngle(ch, cur[ch] + (target > cur[ch] ? 1 : -1));
    delay(msPerDeg);
  }
}

void ringColor(uint32_t c) {
  for (int i = 0; i < LED_COUNT; i++) ring.setPixelColor(i, c);
  ring.show();
}

// ---- 三种动作 ----
void quickPop(int m) {                        // 快速弹出, 停一会儿, 缩回
  moveTo(m, extendTo(1.0), 1);
  delay(random(800, 2500));
  moveTo(m, IN_ANGLE, 3);
}

void tease(int m) {                           // 慢慢探出, 左右抖动挑逗, 突然缩回
  float f = random(50, 90) / 100.0;
  moveTo(m, extendTo(f), 6);
  int n = random(3, 7);
  for (int i = 0; i < n; i++) {
    moveTo(m, extendTo(f - 0.15), 2);
    moveTo(m, extendTo(f), 2);
    delay(random(100, 500));
  }
  moveTo(m, IN_ANGLE, 1);
}

void fakeOut(int m) {                         // 只探一点点就缩回
  moveTo(m, extendTo(0.3), 2);
  delay(random(200, 600));
  moveTo(m, IN_ANGLE, 1);
}

void play(int m) {
  ringColor(Adafruit_NeoPixel::ColorHSV(random(0, 65535), 255, LED_BRIGHT));
  int r = random(100);
  if (r < 45) quickPop(m);
  else if (r < 80) tease(m);
  else fakeOut(m);
  delay(150);
  release(m);
}

void rest(unsigned long ms) {                 // 休息: 舵机全部断电, 灯慢呼吸
  for (int i = 0; i < N_MOUTH; i++) release(i);
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    float b = (sin((millis() - t0) / 1500.0) + 1) / 2;
    ringColor(ring.Color(0, (int)(8 * b), (int)(25 * b + 2)));
    delay(30);
  }
}

void setup() {
  pwm.begin();
  pwm.setPWMFreq(50);
  ring.begin();
  ring.setBrightness(255);
  ringColor(ring.Color(0, LED_BRIGHT, 0));
  randomSeed(analogRead(A0));
  for (int i = 0; i < N_MOUTH; i++) {         // 逐个归位, 避免同时启动电流过大
    setAngle(i, IN_ANGLE);
    delay(300);
    release(i);
  }
  for (int i = 0; i < N_MOUTH; i++) {         // 开机自检: 按顺序各伸缩一次
    setAngle(i, IN_ANGLE);
    moveTo(i, OUT_ANGLE, 3);
    moveTo(i, IN_ANGLE, 3);
    release(i);
  }
}

void loop() {
  unsigned long t0 = millis();
  while (millis() - t0 < (unsigned long)PLAY_MIN * 60000UL) {
    int m;
    do { m = random(N_MOUTH); } while (m == lastMouth);
    lastMouth = m;
    setAngle(m, IN_ANGLE);
    play(m);
    ringColor(ring.Color(0, 0, 10));
    delay(random(800, 4000));                 // 随机等待, 让猫猜不到下一次
  }
  rest((unsigned long)REST_MIN * 60000UL);
}
