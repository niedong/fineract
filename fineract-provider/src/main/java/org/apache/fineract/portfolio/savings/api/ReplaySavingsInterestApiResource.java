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
package org.apache.fineract.portfolio.savings.api;

import jakarta.ws.rs.DefaultValue;
import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import jakarta.ws.rs.Produces;
import jakarta.ws.rs.QueryParam;
import jakarta.ws.rs.core.MediaType;
import java.util.Map;
import lombok.RequiredArgsConstructor;
import org.apache.fineract.infrastructure.security.service.PlatformSecurityContext;
import org.apache.fineract.portfolio.savings.jobs.postinterestforsavings.PostInterestForSavingTasklet;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Path("/v1/internal/replay/savings-interest")
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(value = "fineract.replay.savings-interest.enabled", havingValue = "true")
public class ReplaySavingsInterestApiResource {

    private final PlatformSecurityContext securityContext;
    private final PostInterestForSavingTasklet tasklet;

    @POST
    @Produces(MediaType.APPLICATION_JSON)
    public Map<String, Object> replayPostSavingsInterest(@QueryParam("threadPoolSize") @DefaultValue("2") int threadPoolSize,
            @QueryParam("batchSize") @DefaultValue("50") int batchSize) {
        securityContext.authenticatedUser();
        if (threadPoolSize < 1 || threadPoolSize > 8 || batchSize < 1 || batchSize > 500) {
            throw new IllegalArgumentException("Replay threadPoolSize must be 1..8 and batchSize must be 1..500");
        }
        long started = System.nanoTime();
        tasklet.runReplay(threadPoolSize, batchSize);
        return Map.of("status", "FINISHED", "threadPoolSize", threadPoolSize, "batchSize", batchSize, "durationMs",
                (System.nanoTime() - started) / 1_000_000L);
    }
}
