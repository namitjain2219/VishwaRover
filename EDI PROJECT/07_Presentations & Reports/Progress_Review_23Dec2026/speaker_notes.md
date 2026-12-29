# Speaker notes

## 1. The rover is built. Now we test it.

Good morning. We are Group 4 and this is Vishwa Rover. On 11 December we had parts on a table. Today the rover is assembled. The software already works in our simulated room. What is left is to load the code and test it on the real rover.

TO SWAP THE PICTURE: right-click it, choose Change Picture, and pick your rover photo. Then delete the '3D model' line under it.

## 2. Rescuers need to see inside before they go in

After a building falls, nobody knows what is inside. There is no GPS indoors and it is dangerous to send a person first. So we send a small rover. It looks around with two phone cameras and the people outside get a map on a laptop.

## 3. It looks, makes a map, and comes home

Three jobs. One, look: the rover stops and both phones take a picture. Two, map: the laptop turns the two pictures into distances and adds them to a 3D map. Three, come home: the laptop finds a free path back to the start. All three pictures here come from our simulation.

## 4. What changed since 11 December

Five things changed. The biggest: the rover is now assembled. The body and wiring were made by an outside contractor from our diagrams, and the software is ours. The slotted disc could not be fitted on our motor, so we moved to a magnet and a Hall sensor. We added a light that shows if the laptop is connected. We also drew full wiring diagrams, and all 53 software tests pass.

## 5. The rover and its parts

The two phones on top are the eyes. The black board is the ESP32, the small computer that runs the wheels. Battery and motor boards sit between the decks. Each wheel is driven and also steers. The two orange labels are new: the wheel sensor and the status light.

TO SWAP THE PICTURE: right-click it, choose Change Picture, pick your photo, then move the line ends to the right parts and delete the '3D model' caption.

## 6. How everything is connected

One battery feeds three voltages. Motors take battery power directly, the steering motors get 6 volts, and the ESP32 gets 5 volts. The ESP32 then talks to every part on the pins shown on the right. These pin numbers are the same ones used in our code.

## 7. A magnet tells us how far the wheel has rolled

A magnet is fixed on the wheel. Each time it passes the sensor we get one count. One full turn is 20.4 centimetres. With one magnet we only know the distance in 20 centimetre jumps. With six magnets each jump is 3.4 centimetres, which is small enough for our map software. If asked: these are calculated from the 65 mm wheel, not measured yet.

CHECK BEFORE PRESENTING: say how many magnets are really on your wheels.

## 8. One light shows if the rover is connected

This is the new status light. If it stays on, the laptop is talking to the rover. If it blinks, the rover has not heard from the laptop for one and a half seconds. The laptop sends a small hello about four times every second. The code is written and compiles. We have not seen it run on the rover yet.

## 9. Two phones see depth the way two eyes do

Look at the two photos. The orange spot moves a lot between them, so it is near. The blue spot moves less, so it is farther away. The computer measures this shift for every spot and works out the distance. This is called stereo vision. In our simulation the middle error was 0.62 percent. We have not measured it with the real phones yet.

## 10. The 3D map our software makes

This is real output from our software, but the room is simulated. The rover stopped 27 times. At each stop the software added new points. You can see the walls, the floor and three boxes: blue, orange and green. The holes are places the cameras never saw clearly.

## 11. Cameras keep the rover from getting lost

The black line is the true path: two metres forward and back. Using only the wheels, the rover thinks it ended 30 centimetres away from the start. When the cameras correct it, the average error falls from 13.8 to about 5 centimetres. We ran it three times and got 4.8, 5.5 and 5.7. This is in simulation. We will repeat the same test on the real floor.

## 12. What is done and what is not

This is our honest status. A filled dot means yes, an empty dot means not yet. Almost everything is made. The mapping work also runs in simulation. But the last column is mostly empty, and that is exactly our work for the coming week. Before we load the code we must change one setting, so that it counts magnets and not disc slots.

UPDATE THIS SLIDE if you test anything before the review.

## 13. How we will test: one step at a time

We go from safe to risky. First load the code. Then run the wheels in the air, so the rover cannot drive off the table. Then the sensors, then the cameras, and only then a full run on the floor. We move to the next step only when the current one passes. If it fails we fix it and repeat.

## 14. Seven days to the demo

This is our plan for the last week. The rover is ready, so each day has one clear goal. The demo is planned for 30 December. The risk is that we have little spare time. If autonomous return is not reliable by the 29th, we will show manual driving with live mapping, and play the simulation for the rest. Thank you.

CHECK BEFORE PRESENTING: confirm these dates with your team and your guide.