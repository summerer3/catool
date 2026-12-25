// =============================================================
// UFO 逗猫玩具 (转塔版) - 校准程序   ※ 装曲柄和滑块之前上传
//
// 接线: ULN2003 的 IN1~IN4 -> D2~D5, 舵机信号 -> D9, 灯环 DIN -> D6
// 需要库: Adafruit NeoPixel (工具 -> 管理库)
//
// 上电后会依次做 3 件事, 请对照观察:
//  [1] 转台慢慢转 90 度再转回来。从上往下看, 先转的方向应该是【逆时针】。
//      不是的话: 把下面 STEPPER_REVERSE 改成 1 (主程序里也改), 重新上传。
//  [2] 转台顺时针转到底, 碰到限位柱后 "咔咔" 响几下 (正常, 这是在找零点),
//      然后停在 0 号出口: 转台上的滑轨正对着 "电源线孔顺时针方向的第一个出口"。
//  [3] 舵机从 "缩回" 慢慢转到 "伸出" 再回来, 重复 3 次。
//      从上往下看, 舵盘先转的方向应该是【顺时针】。
//      不是的话: 把 SERVO_REVERSE 改成 1 (主程序里也改), 重新上传。
//  最后舵机停在 "伸出" 位置不动 (绿灯), 这时:
//      装曲柄: 曲柄沿滑轨指向外面 (指向 0 号出口);
//      装滑块: 从滑轨外段 (没有唇边的那段) 由上往下放, 长槽套住曲柄上的销子。
// =============================================================
#include <Servo.h>
#include <Adafruit_NeoPixel.h>

#define STEPPER_REVERSE 0
#define SERVO_REVERSE 0

const int COIL[4] = {2, 3, 4, 5};
const int SERVO_PIN = 9;
const int LED_PIN = 6;
const long STEPS_PER_REV = 4076;     // 28BYJ-48 半步模式一圈的步数
const float HOME_DEG = -26.0;        // 碰到限位柱时毛刷杆所在角度

const int IN_ANGLE  = SERVO_REVERSE ? 5 : 175;
const int OUT_ANGLE = SERVO_REVERSE ? 175 : 5;

Servo servo;
Adafruit_NeoPixel ring(12, LED_PIN, NEO_GRB + NEO_KHZ800);
const byte SEQ[8][4] = {{1,0,0,0},{1,1,0,0},{0,1,0,0},{0,1,1,0},{0,0,1,0},{0,0,1,1},{0,0,0,1},{1,0,0,1}};
int phase = 0;
float turretDeg = 0;

void coilsOff() { for (int i = 0; i < 4; i++) digitalWrite(COIL[i], LOW); }

// 正数 = 逆时针 (从上往下看)
void stepBy(long n, int usPerStep) {
  int dir = (n > 0) ? 1 : -1;
  if (STEPPER_REVERSE) dir = -dir;
  for (long i = 0; i < labs(n); i++) {
    phase = (phase + dir + 8) % 8;
    for (int c = 0; c < 4; c++) digitalWrite(COIL[c], SEQ[phase][c]);
    delayMicroseconds(usPerStep);
  }
  coilsOff();
}

void turnDeg(float d, int usPerStep) {
  stepBy((long)(d / 360.0 * STEPS_PER_REV), usPerStep);
  turretDeg += d;
}

void home() {
  turnDeg(-380, 1500);               // 一定会碰到限位柱, 碰到后电机打滑不会坏
  turretDeg = HOME_DEG;
}

int angleToUs(int a) { return 500 + (long)a * 1900 / 180; }   // SG90: 500~2400us 对应 0~180 度

void servoMove(int from, int to) {
  int s = (to > from) ? 1 : -1;
  for (int a = from; a != to; a += s) {
    servo.writeMicroseconds(angleToUs(a));
    delay(15);
  }
  servo.writeMicroseconds(angleToUs(to));
}

void color(byte r, byte g, byte b) {
  for (int i = 0; i < 12; i++) ring.setPixelColor(i, ring.Color(r, g, b));
  ring.show();
}

void setup() {
  for (int i = 0; i < 4; i++) pinMode(COIL[i], OUTPUT);
  ring.begin();
  servo.writeMicroseconds(angleToUs(IN_ANGLE));   // 先写角度再接通, 避免跳到 90 度
  servo.attach(SERVO_PIN);
  delay(500);

  color(0, 0, 40);                   // 蓝灯: [1] 转向测试
  turnDeg(90, 1500);
  delay(1000);
  turnDeg(-90, 1500);
  delay(1000);

  color(40, 20, 0);                  // 黄灯: [2] 找零点并停在 0 号出口
  home();
  turnDeg(0 - turretDeg, 1500);
  delay(1000);

  color(40, 0, 40);                  // 紫灯: [3] 舵机转向测试
  for (int k = 0; k < 3; k++) {
    servoMove(IN_ANGLE, OUT_ANGLE);
    delay(800);
    servoMove(OUT_ANGLE, IN_ANGLE);
    delay(1500);
  }
  servoMove(IN_ANGLE, OUT_ANGLE);
  color(0, 40, 0);                   // 绿灯: 完成, 舵机保持在 "伸出" 位置, 可以装曲柄和滑块
}

void loop() {}
