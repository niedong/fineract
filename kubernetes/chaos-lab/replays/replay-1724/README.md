# FINERACT-1724 JMS session leak replay

The regression image restores the pre-PR #3081 behavior: sessions created by
`JMSMultiExternalEventProducer` are not closed and therefore are not returned
to Spring's `CachingConnectionFactory` session cache.

Deploy the bounded ActiveMQ service and enable these application properties:

```text
FINERACT_REPLAY_JMS_SESSION_LEAK_ENABLED=true
FINERACT_EXTERNAL_EVENTS_PRODUCER_JMS_ENABLED=true
FINERACT_EXTERNAL_EVENTS_PRODUCER_JMS_BROKER_URL=tcp://activemq:61616
FINERACT_EXTERNAL_EVENTS_PRODUCER_JMS_QUEUE_NAME=fineract.replay.events
FINERACT_EXTERNAL_EVENTS_PRODUCER_JMS_PRODUCER_COUNT=4
```

Use the same base ID against regression and fixed images:

```powershell
$id = "replay-1724-$([guid]::NewGuid())"
python replay_jms_session_leak.py --phase regression --correlation-id $id
python replay_jms_session_leak.py --phase fixed --correlation-id $id
```

The measured workload is Fineract's real JMS external-event producer. The
endpoint caps batches, events, and payload size so the 1C/2G VPS remains
recoverable.
