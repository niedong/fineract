/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements. See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership. The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License. You may obtain a copy of the License at
 *
 * http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied. See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
package org.apache.fineract.infrastructure.core.api;

import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.lang.management.ManagementFactory;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.event.external.producer.jms.JMSMultiExternalEventProducer;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/** Bounded replay-only entry point for FINERACT-1724's real JMS producer path. */
@Path("/v1/internal/replay/jms-session-leak")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.jms-session-leak.enabled", havingValue = "true")
public class ReplayJmsSessionLeakApiResource {

    private static final int MAX_BATCHES = 200;
    private static final int MAX_EVENTS_PER_BATCH = 20;
    private static final int MAX_PAYLOAD_BYTES = 16384;

    private final PlatformSecurityContext securityContext;
    private final JMSMultiExternalEventProducer producer;

    @POST
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Object> replayJmsSessionLeak(@QueryParam("batches") Integer batches,
            @QueryParam("eventsPerBatch") Integer eventsPerBatch,
            @QueryParam("payloadBytes") Integer payloadBytes) {
        securityContext.authenticatedUser();
        final int selectedBatches = batches == null ? 50 : batches;
        final int selectedEvents = eventsPerBatch == null ? 4 : eventsPerBatch;
        final int selectedPayloadBytes = payloadBytes == null ? 1024 : payloadBytes;
        if (selectedBatches <= 0 || selectedBatches > MAX_BATCHES || selectedEvents <= 0 || selectedEvents > MAX_EVENTS_PER_BATCH
                || selectedPayloadBytes <= 0 || selectedPayloadBytes > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Replay bounds: batches 1..200, eventsPerBatch 1..20, payloadBytes 1..16384");
        }

        final byte[] payload = new byte[selectedPayloadBytes];
        Arrays.fill(payload, (byte) 'x');
        final List<byte[]> events = Collections.nCopies(selectedEvents, payload);
        final long heapBefore = ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed();
        final long started = System.nanoTime();
        for (int batch = 0; batch < selectedBatches; batch++) {
            producer.sendEvents(Map.of((long) batch, events));
        }
        return Map.of("batches", selectedBatches, "eventsPerBatch", selectedEvents, "payloadBytes", selectedPayloadBytes, "durationMs",
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started), "heapUsedBefore", heapBefore, "heapUsedAfter",
                ManagementFactory.getMemoryMXBean().getHeapMemoryUsage().getUsed());
    }
}
