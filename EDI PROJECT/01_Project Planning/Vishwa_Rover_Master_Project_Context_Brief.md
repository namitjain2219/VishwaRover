# VISHWA ROVER – MASTER PROJECT CONTEXT AND DEVELOPMENT BRIEF

> **Purpose:** This document is the handoff brief for another AI agent. It records the current project direction, constraints, proposed architecture, unresolved decisions, and development expectations.
>
> **Status discipline:** Do not treat a proposed component or untested capability as finalized. Distinguish confirmed constraints, candidate hardware, and experimentally validated results.

## 1. Project Overview

Vishwa Rover is a low-cost, Wi-Fi-controlled robotic platform intended for search-and-rescue support, confined-space inspection, and hazardous-environment exploration.

The primary objective is to develop a rover that can remotely explore an environment, capture its surroundings through wireless cameras, and generate a useful 3D representation of the environment using laptop-based processing.

This must be more than a basic remote-controlled robot with a camera. The central technical objective is an affordable environmental-perception and 3D-mapping system.

## 2. Strict V1 Constraints

These are the project requirements to preserve:

1. The complete V1 project must cost **strictly less than ₹10,000**.
2. Target expenditure is approximately **₹8,000**, leaving around ₹2,000 as contingency.
3. The camera system must operate wirelessly.
4. Cameras must transmit their feeds to a laptop over Wi-Fi.
5. Do not use a USB camera data connection to the laptop.
6. All computationally intensive image processing and 3D reconstruction must happen on the laptop.
7. Do not use Raspberry Pi or Radxa in V1.
8. Do not add a dedicated onboard computer in V1.
9. ESP32 is responsible for movement control and basic sensor interfacing—not 3D reconstruction.
10. The laptop is sufficient for data storage; no dedicated rover storage is required.
11. Free cloud services may be used only if genuinely useful; paid cloud infrastructure is not required.
12. The initial camera arrangement should be fixed and forward-facing. A rotating 360-degree mechanism is not part of the initial design.
13. Do not compromise the main 3D-mapping objective merely to reduce hardware cost.
14. Verify component specifications, compatibility, availability, and prices before recommending or purchasing them.

## 3. Camera System

### Selected architecture

The agreed architectural direction is **two wireless cameras arranged as a stereo-vision pair**.

Initial camera performance target:

- Resolution: 720p or better.
- Frame rate: target 30 FPS.
- Wi-Fi connectivity and wireless streaming to the laptop.
- Better image quality and practical performance than ESP32-CAM.
- Accessible video streams on the laptop.
- Suitable for stereo depth estimation.
- Both cameras must be usable simultaneously.

### Candidate discussed—not finally approved

TP-Link Tapo C120 was considered as a potential candidate. The previously discussed specification was up to 20 FPS, so it does not automatically satisfy the original 30 FPS target. Treat it as a candidate requiring verification, not as a finalized purchase decision.

### Camera research checklist

Investigate:

- RTSP and ONVIF support, including whether these are available on the exact model and firmware.
- Simultaneous stream accessibility.
- Actual resolution and frame rate under the intended streaming mode.
- Video latency and frame drops.
- Image quality, focus, exposure, and distortion.
- Stereo synchronization possibilities.
- Whether the camera permits stable, repeatable camera settings.
- Total cost for two cameras and any required accessories.

**Important:** A camera supporting Wi-Fi is not automatically suitable for stereo vision. Assess the complete pair and its synchronization behaviour.

## 4. Hardware Architecture

The rover is expected to contain:

- Chassis and mechanical mounting.
- DC motors and wheels.
- Compatible motor driver.
- ESP32.
- Battery and power-management components.
- Two wireless cameras.
- Camera mounting arrangement.
- Necessary basic sensors, wiring, connectors, and mechanical hardware.

### ESP32 responsibilities

- Motor control.
- Receiving movement commands.
- Basic sensor interfacing.
- Communication with the operator's control system.

### Laptop responsibilities

- Receiving both camera streams.
- Stereo camera calibration.
- Image processing.
- Depth estimation.
- 3D reconstruction.
- Point-cloud generation.
- Visualization.
- Data storage.

The laptop is the central computational unit in V1.

## 5. Proposed Software Architecture

Investigate a practical implementation using:

- Python.
- OpenCV.
- Stereo camera calibration.
- Stereo correspondence and disparity estimation.
- Depth-map generation.
- Point-cloud reconstruction.
- Suitable 3D visualization tools.

Potential future capabilities include:

- Visual odometry.
- SLAM.
- Environment mapping.
- Obstacle awareness.
- Improved localization.

Do not introduce complicated SLAM or AI frameworks before establishing a reliable stereo-depth pipeline. Begin with a working, measurable stereo-vision prototype.

## 6. Main Research Objective

A key project requirement is to identify a meaningful technical contribution. Do not simply implement an existing stereo-vision algorithm and present it as original research.

Study relevant research papers and identify:

- Existing methods and their assumptions.
- Their limitations.
- Practical problems in low-cost wireless stereo systems.
- Sources of depth and reconstruction errors.
- Possible accuracy-improvement techniques.

Investigate whether a custom algorithm or hybrid approach could improve reconstruction accuracy or consistency.

Potential research directions—not confirmed solutions—include:

- Stereo-calibration improvement.
- Robust disparity estimation.
- Noise reduction.
- Adaptive matching.
- Low-light performance.
- Confidence-based depth filtering.
- Reconstruction consistency.

Any claimed improvement must be supported by experiments and comparison against a baseline. Do not claim an algorithm has been developed or validated until it has actually been implemented and tested.

## 7. Budget and Quotation Requirements

- **Absolute ceiling:** ₹10,000 for the complete V1 rover.
- **Target:** approximately ₹8,000.
- **Contingency:** approximately ₹2,000.

Prepare a detailed component quotation containing:

- Component name and exact model number.
- Quantity.
- Individual price and line total.
- Product image.
- Direct purchase link.
- Seller.
- Relevant technical specifications.
- Compatibility explanation.

Compare suppliers where practical. Verify that the complete configuration includes all essential items, including cables, connectors, power electronics, mounts, and mechanical hardware.

Do not hide expenses or exclude essential components to make the quotation appear cheaper. Clearly label estimated prices; do not present them as verified live cart prices.

An earlier quotation total of ₹8,052.62 plus a 10% contingency (₹805.26), giving ₹8,857.88, was discussed. This was a proposal, **not a verified final purchase-cart price**. Recheck every line item and compatibility before relying on it.

## 8. Version 1 and Version 2

### Version 1 – Current project

- Two wireless stereo cameras.
- Wi-Fi transmission to laptop.
- ESP32-based movement control.
- Laptop-only image processing and 3D reconstruction.
- No onboard computer.
- No dedicated rover storage.
- Complete hardware cost strictly below ₹10,000.

### Version 2 – Possible future upgrade

A future migration to an onboard processing platform may provide greater independence from the laptop and enable more advanced real-time capabilities.

V2 requirements must not increase V1 costs or force an onboard computer into the first version.

## 9. Development Stages

1. Finalize and procure compatible hardware.
2. Assemble the rover and implement ESP32-based movement control.
3. Establish wireless connectivity for both cameras.
4. Receive both video streams on the laptop simultaneously.
5. Test latency, frame rate, dropped frames, and synchronization.
6. Calibrate the stereo camera arrangement.
7. Implement stereo depth estimation.
8. Generate and visualize a 3D point cloud.
9. Investigate and implement a possible accuracy-improvement contribution.
10. Integrate movement, camera feeds, and mapping.
11. Conduct experiments and document measurable results.

## 10. Key Technical Risks to Resolve

1. **Stereo synchronization:** Independent Wi-Fi cameras may not capture corresponding frames at the same instant. This can significantly affect depth estimation.
2. **Camera calibration:** The cameras must have a stable relative position and orientation, and their stereo calibration must be repeatable.
3. **Wireless latency and frame drops:** Both streams must be sufficiently stable for the intended mapping workflow.
4. **Depth quality:** A point cloud can be generated without being accurate. Validate depth against known distances or reference measurements.
5. **Mapping versus reconstruction:** Stereo depth and a point cloud from individual frames do not automatically provide a consistent, globally aligned 3D map. Determine whether visual odometry or SLAM is required for the intended outcome.
6. **Power and compatibility:** Verify motor stall current, driver ratings, battery capability, voltage regulation, and electrical noise.
7. **Budget completeness:** Ensure the total includes every essential component and shipping costs where applicable.

## 11. How the AI Agent Must Assist

Act as a multidisciplinary technical research and development assistant with expertise in robotics, embedded systems, computer vision, stereo vision, 3D reconstruction, mechanical engineering, electronics, Python, and research methodology.

Working rules:

1. Preserve all confirmed project constraints.
2. Clearly distinguish finalized decisions, proposed options, and experimentally validated results.
3. Never invent technical specifications, research findings, prices, links, or experimental results.
4. Search for exact models and reliable technical documentation before recommending hardware.
5. Explain why each component is suitable for this project.
6. Check compatibility across the complete architecture.
7. Keep the complete V1 system below ₹10,000.
8. Prioritize actual functionality over impressive-looking specifications.
9. Challenge technically weak assumptions rather than blindly agreeing.
10. Do not redesign the architecture without explaining why the current approach cannot satisfy the objective.
11. Do not claim the rover has achieved 3D mapping until a working system has been tested.
12. Keep recommendations realistic for a student project and explain the implementation steps.

## 12. The Main Engineering Question

**Can we develop a reliable, affordable, wireless stereo-vision rover that explores an environment and generates a useful 3D representation using a laptop for all computational processing, while keeping the complete V1 hardware cost below ₹10,000?**

All technical decisions should be evaluated against this question.

## 13. Recommended Immediate Next Step

Before purchasing the complete hardware set, prove the feasibility of the wireless stereo-vision system.

Prioritize:

1. Identify camera pairs that genuinely meet the requirements and budget.
2. Verify that both streams can be accessed simultaneously on a laptop.
3. Measure latency, frame rate, and frame synchronization behaviour.
4. Test stereo calibration and depth estimation.
5. Validate depth against known distances.
6. Only then freeze the camera choice and complete the hardware quotation.

This reduces the risk of spending most of the project budget on cameras that cannot support the actual 3D-mapping objective.
