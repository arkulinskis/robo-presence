"""Compile the Arduino bridge sketch with a small stand-in for the Arduino library and check that it stops by itself.
Needs Docker (alpine + g++, about a minute the first time):   python tools/testing/sketch_host.py
It proves the sketch's logic compiles and the 700 ms watchdog fires. It is not a test on a real board."""
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKETCH = (ROOT / "robot/arduino/robopresence_bridge/robopresence_bridge.ino").read_text(encoding="utf-8")
HOST = r'''
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
typedef unsigned char byte;
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT 0
enum { A0 = 14, A1, A2, A3, A4, A5, A6, A7 };
#define F(x) x
#define constrain(v, a, b) ((v) < (a) ? (a) : (v) > (b) ? (b) : (v))
unsigned long T = 0; int PIN[32], PWM[32];
unsigned long millis() { return T; }
void delayMicroseconds(int) {}
void pinMode(int, int) {}
void digitalWrite(int p, int v) { PIN[p] = v; }
void analogWrite(int p, int v) { PWM[p] = v; }
int analogRead(int) { return 512; }
unsigned long pulseIn(int, int, unsigned long) { return 5800; }
struct Ser {
  std::string in, out;
  void begin(long) {}
  int available() { return (int)in.size(); }
  char read() { char c = in[0]; in.erase(0, 1); return c; }
  void print(const char* s) { out += s; }  void print(char c) { out += c; }  void print(int v) { out += std::to_string(v); }
  void print(float v, int) { char b[24]; snprintf(b, 24, "%.2f", v); out += b; }
  void println() { out += "\n"; }
  template <class X> void println(X x) { print(x); out += "\n"; }
} Serial;
'''
SERVO = "struct Servo { int v; void attach(int) {} void write(int x) { v = x; } };\n"
TEST = r'''
#define CHECK(c, m) do { if (!(c)) { printf("FAIL %s\n", m); return 1; } } while (0)
int main() {
  setup(); Serial.in = "?\n"; loop();
  CHECK(Serial.out.find("PART id=drive type=drive") != std::string::npos && Serial.out.find("END") != std::string::npos, "hello");
  Serial.in = "D 60 60\n"; loop();
  CHECK(PWM[5] == 153 && PWM[6] == 153, "drives");
  unsigned long t0 = T;
  while ((PWM[5] || PWM[6]) && T < t0 + 5000) { T += 5; loop(); }
  printf("Arduino: no command for %lu ms, wheels off\n", T - t0);
  CHECK(T - t0 >= 700 && T - t0 <= 710, "watchdog time");
  Serial.in = "D -50 50\n"; loop(); CHECK(PIN[7] == 0 && PIN[8] == 1 && PIN[4] == 1, "turns");
  Serial.in = "B horn 1\nX\n"; loop(); CHECK(!PWM[5] && !PWM[6] && !PIN[3], "X stops wheels and horn");
  Serial.in = "R\n"; loop(); CHECK(Serial.out.find("distance=100.0") != std::string::npos, "sonar");
  puts("SKETCH OK");
}
'''
src = HOST + SKETCH.replace("#include <Servo.h>", SERVO).replace("void setup()", "void hello(); void readings();\nvoid setup()", 1) + TEST
r = subprocess.run(["docker", "run", "--rm", "-i", "alpine:latest", "sh", "-c",
                    "apk add -q g++ >/dev/null 2>&1; cat > /t.cpp; g++ -w -fpermissive -o /t /t.cpp && /t"], input=src, text=True, capture_output=True)
print(r.stdout + r.stderr[-3000:])
sys.exit(0 if "SKETCH OK" in r.stdout else 1)
