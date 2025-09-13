# Azure Monitoring Packs - Pack Creation tool

This tool intends to help creating new packs for the Azure Monitoring packs.
The packs have a specific format for packs described [here](https://raw.githubusercontent.com/Azure/AzureMonitorStarterPacks/refs/heads/main/Docs/authoring.md). The format is not too hard to build from scratch but the use of OpenAI and Azure Foundry (or another AI Model, in the cloud or local) can help expedite the creation of the packs.

## Setup

## Using the Application

Open the browser interface. If running locally, it will be similar to this:
![Initial Screen](Docs/initialscreen.png)

Use a test prompt like:

```
I need to create simple pack to monitor the following in a windows machine with Event IDs 9000, 9001 and 9002 in the system event log
Also add Events 3233 and 3234 in the Application event log for the Microsoft-Windows-WAS provider.
Add these performance counters:
\Web Service(_Total)\Bytes Received/sec
\Web Service(_Total)\Current Connections

Add an alert when any of these events is detected and call it Myapp1 alert (events 9000, 9001 and 9002"
Call the pack MyApp_Events9000_9002 and tag it simply MyApp1
```
Submit Request.

The answer should look something like this:
```
{
  "Packs": [
    {
      "Name": "MyApp_Events9000_9002",
      "Tag": "MyApp1",
      "Description": "Monitors Windows System events 9000-9002, WAS Application events 3233/3234, and Web Service performance counters.",
      "OS": "Windows",
      "Rules": [
        {
          "Rulename": "MyApp1EventsAndPerf",
          "RuleType": "EventPerformance",
          "RuleNamePath": "dcr-basicWinVM.bicep",
          "xPathQueries": [
            "System!*[System[(EventID=9000 or EventID=9001 or EventID=9002)]]",
            "Application!*[System[Provider[@Name=\\'Microsoft-Windows-WAS\\'] and (EventID=3233 or EventID=3234)]]"
          ],
          "performanceCounters": [
            "\\\\Web Service(_Total)\\\\Bytes Received/sec",
            "\\\\Web Service(_Total)\\\\Current Connections"
          ]
        }
      ],
      "Alerts": [
        {
          "alertRuleDescription": "Alert when System events 9000, 9001 or 9002 are logged.",
          "alertRuleDisplayName": "Myapp1 alert (events 9000, 9001 and 9002)",
          "alertRuleName": "AlertRule-MyApp1-Events9000-9002",
          "alertRuleSeverity": 2,
          "autoMitigate": false,
          "evaluationFrequency": "PT5M",
          "windowSize": "PT15M",
          "alertType": "rows",
          "query": "Event | where EventLog == 'System' and EventID in (9000, 9001, 9002)"
        }
      ]
    }
  ]
}
```
Ignore the possible friendly response and the {Packs: [] }surrounding piece using solely the packs themselves:
```
    {
      "Name": "MyApp_Events9000_9002",
      "Tag": "MyApp1",
      "Description": "Monitors Windows System events 9000-9002, WAS Application events 3233/3234, and Web Service performance counters.",
      "OS": "Windows",
      "Rules": [
        {
          "Rulename": "MyApp1EventsAndPerf",
          "RuleType": "EventPerformance",
          "RuleNamePath": "dcr-basicWinVM.bicep",
          "xPathQueries": [
            "System!*[System[(EventID=9000 or EventID=9001 or EventID=9002)]]",
            "Application!*[System[Provider[@Name=\\'Microsoft-Windows-WAS\\'] and (EventID=3233 or EventID=3234)]]"
          ],
          "performanceCounters": [
            "\\\\Web Service(_Total)\\\\Bytes Received/sec",
            "\\\\Web Service(_Total)\\\\Current Connections"
          ]
        }
      ],
      "Alerts": [
        {
          "alertRuleDescription": "Alert when System events 9000, 9001 or 9002 are logged.",
          "alertRuleDisplayName": "Myapp1 alert (events 9000, 9001 and 9002)",
          "alertRuleName": "AlertRule-MyApp1-Events9000-9002",
          "alertRuleSeverity": 2,
          "autoMitigate": false,
          "evaluationFrequency": "PT5M",
          "windowSize": "PT15M",
          "alertType": "rows",
          "query": "Event | where EventLog == 'System' and EventID in (9000, 9001, 9002)"
        }
      ]
    }
```
Head to the Azure Monitoring Packs workbook in the Packs area and paste the content:
![alt text](Docs/import.png)


Click on Import Pack Definition and confirm the import. After the import is completed, the packs will be updated and it will be avaialble to be used to monitor virtual machines and Arc servers. The backend process can take a few minutes and the status can be checked in the Logs area.

![alt text](Docs/NewPacks.png)