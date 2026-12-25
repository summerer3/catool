// =============================================================
// UFO 逗猫玩具 - 校准程序 (装曲柄之前上传)
// 硬件: Arduino Nano + PCA9685 舵机驱动板 + 6 个 SG90 (通道 0~5)
// 需要库: Adafruit PWM Servo Driver Library
//
// 上电后:
//   1) 6 个舵机依次转到 "缩回" 位置
//   2) 0 号通道的舵机慢慢转到 "伸出" 再转回来 (重复 3 次), 用来看转向
//   3) 全部停在 "缩回" 位置不动 -> 此时安装曲柄, 让曲柄指向玩具中心
//
// 看转向: 从上往下看 0 号舵机的舵盘, 从缩回转到伸出时应该是【顺时针】。
//         如果是逆时针, 把下面 REVERSE 改成 1, 重新上传 (主程序里也要改成 1)。
// =============================================================
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>

#define REVERSE 0            // 舵机转向: 0 或 1, 必须和主程序一致

Adafruit_PWMServoDriver pwm = Adafruit_PWMServoDriver();
const int N_MOUTH = 6;
const int IN_ANGLE  = REVERSE ? 5 : 175;   // 缩回
const int OUT_ANGLE = REVERSE ? 175 : 5;   // 伸出

uint16_t angleToTicks(int angle) {
  float us = 500.0 + angle / 180.0 * 1900.0;   // SG90: 500~2400us 对应 0~180 度
  return (uint16_t)(us / 20000.0 * 4096.0);
}

void setAngle(int ch, int angle) { pwm.setPWM(ch, 0, angleToTicks(angle)); }

void sweep(int ch, int from, int to) {
  int step = (to > from) ? 1 : -1;
  for (int a = from; a != to; a += step) {
    setAngle(ch, a);
    delay(15);
  }
  setAngle(ch, to);
}

void setup() {
  Serial.begin(9600);
  pwm.begin();
  pwm.setPWMFreq(50);
  delay(100);
  for (int i = 0; i < N_MOUTH; i++) {
    setAngle(i, IN_ANGLE);
    delay(300);
  }
  Serial.println("All servos at IN position.");
  delay(3000);
  for (int k = 0; k < 3; k++) {
    Serial.println("Servo 0: IN -> OUT (should turn CLOCKWISE seen from top)");
    sweep(0, IN_ANGLE, OUT_ANGLE);
    delay(800);
    sweep(0, OUT_ANGLE, IN_ANGLE);
    delay(1500);
  }
  Serial.println("Holding IN position. Mount the cranks pointing to the center now.");
}

void loop() {
  // 保持缩回位置
}
