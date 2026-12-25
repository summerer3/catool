// =============================================================
// UFO 逗猫玩具 (转塔版) - 主程序
//
// 接线: ULN2003 的 IN1~IN4 -> D2~D5, 舵机信号 -> D9, 灯环 DIN -> D6
// 需要库: Adafruit NeoPixel (工具 -> 管理库)
//
// 行为:
//   开机: 转台找零点 (碰限位柱会 "咔咔" 响几秒, 正常)
//   玩耍 PLAY_MIN 分钟: 转台随机转到一个出口 -> 毛刷弹出/挑逗/假动作 -> 缩回 -> 换下一个口
//                       偶尔转到两个口之间停住 "埋伏", 让猫猜不到
//   休息 REST_MIN 分钟: 电机全部断电, 灯慢呼吸
// =============================================================
#include <Servo.h>
#include <Adafruit_NeoPixel.h>

#define STEPPER_REVERSE 0    // 与校准程序保持一致
#define SERVO_REVERSE 0      // 与校准程序保持一致
#define PLAY_MIN 10          // 每轮玩多少分钟
#define REST_MIN 20          // 每轮休息多少分钟
#define LED_BRIGHT 60        // 0~255, 太亮会吓到猫

const int COIL[4] = {2, 3, 4, 5};
const int SERVO_PIN = 9;
const int LED_PIN = 6;
const long STEPS_PER_REV = 4076;
const float HOME_DEG = -26.0;
const int N_MOUTH = 6;

const int IN_ANGLE  = SERVO_REVERSE ? 5 : 175;
const int OUT_ANGLE = SERVO_REVERSE ? 175 : 5;

Servo servo;
Adafruit_NeoPixel ring(12, LED_PIN, NEO_GRB + NEO_KHZ800);
const byte SEQ[8][4] = {{1,0,0,0},{1,1,0,0},{0,1,0,0},{0,1,1,0},{0,0,1,0},{0,0,1,1},{0,0,0,1},{1,0,0,1}};
int phase = 0;
float turretDeg = 0;
int curMouth = 0;
int servoAngle = IN_ANGLE;

// ---------- 转台 ----------
void coilsOff() { for (int i = 0; i < 4; i++) digitalWrite(COIL[i], LOW); }

void stepBy(long n, int usPerStep) {          // 正数 = 逆时针
  int dir = (n > 0) ? 1 : -1;
  if (STEPPER_REVERSE) dir = -dir;
  for (long i = 0; i < labs(n); i++) {
    phase = (phase + dir + 8) % 8;
    for (int c = 0; c < 4; c++) digitalWrite(COIL[c], SEQ[phase][c]);
    delayMicroseconds(usPerStep);
  }
  coilsOff();                                  // 不转时断电: 安静、不发热, 减速箱自锁不会乱转
}

void turnTo(float deg, int usPerStep) {
  stepBy((long)((deg - turretDeg) / 360.0 * STEPS_PER_REV), usPerStep);
  turretDeg = deg;
}

void home() {
  stepBy(-(long)(380.0 / 360.0 * STEPS_PER_REV), 1500);
  turretDeg = HOME_DEG;
}

// ---------- 舵机 ----------
int extendTo(float f) { return IN_ANGLE + (int)((OUT_ANGLE - IN_ANGLE) * f); }

int angleToUs(int a) { return 500 + (long)a * 1900 / 180; }   // SG90: 500~2400us 对应 0~180 度

void servoTo(int target, int msPerDeg) {
  if (!servo.attached()) {
    servo.writeMicroseconds(angleToUs(servoAngle));          // 先写当前角度再接通, 避免跳到 90 度
    servo.attach(SERVO_PIN);
  }
  while (servoAngle != target) {
    servoAngle += (target > servoAngle) ? 1 : -1;
    servo.writeMicroseconds(angleToUs(servoAngle));
    delay(msPerDeg);
  }
}

void retract() {
  servoTo(IN_ANGLE, 1);
  delay(200);
  servo.detach();                              // 不出力, 安静省电
}

void quickPop() {                              // 快速弹出, 停一会儿, 缩回
  servoTo(extendTo(1.0), 1);
  delay(random(800, 2500));
  retract();
}

void tease() {                                 // 慢慢探出, 抖动挑逗, 突然缩回
  float f = random(55, 95) / 100.0;
  servoTo(extendTo(f), 6);
  int n = random(3, 7);
  for (int i = 0; i < n; i++) {
    servoTo(extendTo(f - 0.2), 2);
    servoTo(extendTo(f), 2);
    delay(random(100, 500));
  }
  retract();
}

void fakeOut() {                               // 只探一点就缩回
  servoTo(extendTo(0.35), 2);
  delay(random(200, 600));
  retract();
}

// ---------- 灯 ----------
void color(uint32_t c) {
  for (int i = 0; i < 12; i++) ring.setPixelColor(i, c);
  ring.show();
}

void rest(unsigned long ms) {
  coilsOff();
  servo.detach();
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    float b = (sin((millis() - t0) / 1500.0) + 1) / 2;
    color(ring.Color(0, (int)(8 * b), (int)(25 * b + 2)));
    delay(30);
  }
}

// ---------- 主流程 ----------
void setup() {
  for (int i = 0; i < 4; i++) pinMode(COIL[i], OUTPUT);
  ring.begin();
  color(ring.Color(0, LED_BRIGHT, 0));
  randomSeed(analogRead(A0));
  servoTo(IN_ANGLE, 2);
  retract();
  home();
  turnTo(0, 1200);
}

void loop() {
  home();                                      // 每轮开始重新找零点, 防止被猫拨歪
  turnTo(60.0 * curMouth, 1200);
  unsigned long t0 = millis();
  while (millis() - t0 < (unsigned long)PLAY_MIN * 60000UL) {
    int speed = random(1000, 2200);            // 每次转速不同 (微秒/步, 越小越快)
    if (random(100) < 20) {                    // 20%: 停在两个口之间 "埋伏"
      int k = random(N_MOUTH - 1);
      turnTo(60.0 * k + 30, speed);
      delay(random(1000, 3000));
    }
    int m;
    do { m = random(N_MOUTH); } while (m == curMouth);
    curMouth = m;
    turnTo(60.0 * m, speed);
    delay(random(300, 1500));

    color(Adafruit_NeoPixel::ColorHSV(random(0, 65535), 255, LED_BRIGHT));
    int r = random(100);
    if (r < 45) quickPop();
    else if (r < 80) tease();
    else fakeOut();
    color(ring.Color(0, 0, 10));
    delay(random(800, 4000));
  }
  rest((unsigned long)REST_MIN * 60000UL);
}
