const int PulsePin = A0;   
int Signal;                

void setup() {
  Serial.begin(115200);   
  pinMode(PulsePin, INPUT);
}

void loop() {
  Signal = analogRead(PulsePin);   
  
  Serial.println(Signal);          
  
  delay(10); 
} 