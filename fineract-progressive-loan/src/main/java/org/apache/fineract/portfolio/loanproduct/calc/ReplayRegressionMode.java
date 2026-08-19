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
package org.apache.fineract.portfolio.loanproduct.calc;

/**
 * Selects the one historical regression that is active in the unified replay lab.
 *
 * <p>
 * The system property is useful for unit tests; deployments normally set {@code FINERACT_REPLAY_SCENARIO}. An empty or
 * unknown value enables neither guarded regression.
 * </p>
 */
public final class ReplayRegressionMode {

    private static final String ACTIVE_SCENARIO = System.getProperty("fineract.replay.scenario",
            System.getenv().getOrDefault("FINERACT_REPLAY_SCENARIO", ""));

    private ReplayRegressionMode() {}

    public static boolean isActive(String issueId) {
        return issueId.equalsIgnoreCase(ACTIVE_SCENARIO) || ("FINERACT-" + issueId).equalsIgnoreCase(ACTIVE_SCENARIO);
    }
}
