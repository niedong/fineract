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
package org.apache.fineract.infrastructure.event.external.api;

import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.core.MediaType;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.event.external.jobs.SendAsynchronousEventsTasklet;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/**
 * Replay-lab-only synchronous entry point for the production asynchronous-event tasklet. It is absent unless the
 * explicit replay property is enabled, allowing the historical repository update to remain inside the incoming HTTP
 * trace and correlation context without requiring a message broker in the constrained lab.
 */
@Path("/v1/internal/replay/external-events")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.external-events.enabled", havingValue = "true")
public class ReplayExternalEventApiResource {

    private final PlatformSecurityContext securityContext;
    private final SendAsynchronousEventsTasklet tasklet;

    @POST
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, String> replaySendQueuedExternalEvents() {
        securityContext.authenticatedUser();
        return Map.of("status", tasklet.execute(null, null).toString());
    }
}
