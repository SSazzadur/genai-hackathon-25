"use client";

import { motion } from "framer-motion";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
	MapPin,
	Calendar,
	Clock,
	DollarSign,
	Star,
	Utensils,
	Bed,
	Car,
	Lightbulb,
	Package,
	Phone,
	Heart,
	Shield,
	Globe,
} from "lucide-react";
import { TripPlanResult } from "@/types/trip";

interface TripResultsProps {
	result: TripPlanResult;
	onNewTrip: () => void;
}

export function TripResults({ result, onNewTrip }: TripResultsProps) {
	const { trip_planner_result } = result;

	const formatCurrency = (amount: number, currency: string) => {
		const currencySymbols: Record<string, string> = {
			INR: "₹",
			USD: "$",
			EUR: "€",
			GBP: "£",
			JPY: "¥",
		};
		return `${currencySymbols[currency] || currency} ${amount.toLocaleString()}`;
	};

	const formatDate = (dateStr: string) => {
		return new Date(dateStr).toLocaleDateString("en-US", {
			weekday: "short",
			month: "short",
			day: "numeric",
		});
	};

	return (
		<div className="min-h-screen bg-gradient-to-br from-background to-muted">
			<div className="container mx-auto px-4 py-6 max-w-7xl">
				{/* Header */}
				<motion.div initial={{ opacity: 0, y: -20 }} animate={{ opacity: 1, y: 0 }} className="text-center mb-6">
					<h1 className="text-3xl font-bold bg-gradient-to-r from-primary to-primary/70 bg-clip-text text-transparent mb-2">
						{trip_planner_result.trip_summary.title}
					</h1>
					<p className="text-muted-foreground mb-4">{trip_planner_result.trip_summary.description}</p>
					<div className="flex justify-center gap-3 flex-wrap">
						<Badge variant="secondary" className="text-sm">
							<Calendar className="w-4 h-4 mr-1" />
							{trip_planner_result.trip_summary.total_days} days
						</Badge>
						<Badge variant="secondary" className="text-sm">
							<MapPin className="w-4 h-4 mr-1" />
							{trip_planner_result.trip_summary.cities.join(", ")}
						</Badge>
						<Badge variant="secondary" className="text-sm">
							<DollarSign className="w-4 h-4 mr-1" />
							{formatCurrency(
								trip_planner_result.trip_summary.estimated_total,
								trip_planner_result.traveler_info.currency
							)}
						</Badge>
					</div>
				</motion.div>

				{/* Main Content Grid */}
				<div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
					{/* Left Column - Itinerary & Highlights */}
					<div className="lg:col-span-2 space-y-6">
						{/* Trip Highlights */}
						{trip_planner_result.trip_summary.highlights?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.1 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Star className="w-5 h-5 text-primary" />
											Trip Highlights
										</CardTitle>
									</CardHeader>
									<CardContent>
										<div className="grid grid-cols-1 md:grid-cols-2 gap-2">
											{trip_planner_result.trip_summary.highlights.map((highlight, index) => (
												<div key={index} className="flex items-center gap-2 text-sm">
													<div className="w-1.5 h-1.5 bg-primary rounded-full" />
													<span>{highlight}</span>
												</div>
											))}
										</div>
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Daily Itinerary */}
						<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.2 }}>
							<Card>
								<CardHeader className="pb-3">
									<CardTitle className="flex items-center gap-2 text-lg">
										<Calendar className="w-5 h-5 text-primary" />
										Daily Itinerary
									</CardTitle>
								</CardHeader>
								<CardContent className="space-y-4">
									{trip_planner_result.days.map((day, index) => (
										<div key={day.date} className="border rounded-lg p-4 bg-muted/20">
											<div className="flex items-center justify-between mb-3">
												<div>
													<h3 className="font-semibold">
														Day {index + 1} - {day.city}
													</h3>
													<p className="text-sm text-muted-foreground">{formatDate(day.date)}</p>
												</div>
												<Badge variant="outline" className="text-xs">
													{day.weather_condition}
												</Badge>
											</div>

											<div className="space-y-2">
												{day.a_plan.slice(0, 3).map((activity, actIndex) => (
													<div key={actIndex} className="flex items-center gap-2 text-sm">
														<Clock className="w-3 h-3 text-primary" />
														<span className="font-medium">{activity.time_start}</span>
														<span>{activity.activity}</span>
														<Badge variant="secondary" className="text-xs">
															{activity.type}
														</Badge>
													</div>
												))}
											</div>

											{day.highlights?.length > 0 && (
												<div className="mt-2 flex flex-wrap gap-1">
													{day.highlights.slice(0, 2).map((highlight, i) => (
														<Badge key={i} variant="outline" className="text-xs">
															{highlight}
														</Badge>
													))}
												</div>
											)}
										</div>
									))}
								</CardContent>
							</Card>
						</motion.div>

						{/* Accommodations */}
						{trip_planner_result.accommodations?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.3 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Bed className="w-5 h-5 text-primary" />
											Accommodations
										</CardTitle>
									</CardHeader>
									<CardContent>
										<div className="grid grid-cols-1 md:grid-cols-2 gap-3">
											{trip_planner_result.accommodations.map((acc, index) => (
												<div key={index} className="border rounded-lg p-3 bg-muted/20">
													<div className="flex justify-between items-start mb-2">
														<div>
															<h4 className="font-medium">{acc.name}</h4>
															<p className="text-sm text-muted-foreground">
																{acc.city} • {acc.type}
															</p>
														</div>
														<div className="text-right">
															<div className="font-medium text-sm">
																{formatCurrency(
																	acc.price_per_night,
																	trip_planner_result.traveler_info.currency
																)}
																/night
															</div>
															<div className="flex items-center gap-1">
																<Star className="w-3 h-3 text-yellow-500" />
																<span className="text-xs">{acc.rating}</span>
															</div>
														</div>
													</div>
													<div className="flex flex-wrap gap-1">
														{acc.amenities.slice(0, 3).map((amenity, i) => (
															<Badge key={i} variant="secondary" className="text-xs">
																{amenity}
															</Badge>
														))}
													</div>
												</div>
											))}
										</div>
									</CardContent>
								</Card>
							</motion.div>
						)}
					</div>

					{/* Right Column - Additional Info */}
					<div className="space-y-6">
						{/* Budget Breakdown */}
						<motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.4 }}>
							<Card>
								<CardHeader className="pb-3">
									<CardTitle className="flex items-center gap-2 text-lg">
										<DollarSign className="w-5 h-5 text-primary" />
										Budget
									</CardTitle>
								</CardHeader>
								<CardContent className="space-y-2">
									{trip_planner_result.budget_breakdown.map(item => (
										<div key={item.category} className="flex items-center justify-between text-sm">
											<span>{item.category}</span>
											<div className="text-right">
												<div className="font-medium">
													{formatCurrency(item.amount, trip_planner_result.traveler_info.currency)}
												</div>
												<div className="text-xs text-muted-foreground">{item.percentage}%</div>
											</div>
										</div>
									))}
								</CardContent>
							</Card>
						</motion.div>

						{/* Local Cuisine */}
						{trip_planner_result.local_cuisine?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.5 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Utensils className="w-5 h-5 text-primary" />
											Local Cuisine
										</CardTitle>
									</CardHeader>
									<CardContent className="space-y-3">
										{trip_planner_result.local_cuisine.map((cuisine, index) => (
											<div key={index}>
												<h4 className="font-medium text-sm mb-1">{cuisine.city}</h4>
												<div className="space-y-1">
													<div className="flex flex-wrap gap-1">
														{cuisine.must_try.slice(0, 3).map((dish, i) => (
															<Badge key={i} variant="secondary" className="text-xs">
																{dish}
															</Badge>
														))}
													</div>
													{cuisine.restaurants.slice(0, 1).map((restaurant, i) => (
														<div key={i} className="text-xs text-muted-foreground">
															{restaurant.name} • {restaurant.price_range}
														</div>
													))}
												</div>
											</div>
										))}
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Transportation */}
						{trip_planner_result.transportation?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.6 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Car className="w-5 h-5 text-primary" />
											Transportation
										</CardTitle>
									</CardHeader>
									<CardContent className="space-y-2">
										{trip_planner_result.transportation.map((transport, index) => (
											<div key={index} className="text-sm">
												<div className="flex justify-between items-center">
													<span>
														{transport.from} → {transport.to}
													</span>
													<span className="font-medium">
														{formatCurrency(
															transport.cost,
															trip_planner_result.traveler_info.currency
														)}
													</span>
												</div>
												<div className="text-xs text-muted-foreground">
													{transport.type} • {transport.duration} • {transport.departure}
												</div>
											</div>
										))}
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Packing List */}
						{trip_planner_result.packing_list?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.7 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Package className="w-5 h-5 text-primary" />
											Packing List
										</CardTitle>
									</CardHeader>
									<CardContent>
										<div className="grid grid-cols-2 gap-1 text-xs">
											{trip_planner_result.packing_list.slice(0, 8).map((item, index) => (
												<div key={index} className="flex items-center gap-1">
													<div className="w-1 h-1 bg-primary rounded-full" />
													<span>{item}</span>
												</div>
											))}
										</div>
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Travel Tips */}
						{trip_planner_result.travel_tips?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.8 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Lightbulb className="w-5 h-5 text-primary" />
											Travel Tips
										</CardTitle>
									</CardHeader>
									<CardContent className="space-y-2">
										{trip_planner_result.travel_tips.map((tipCategory, index) => (
											<div key={index}>
												<h4 className="font-medium text-sm flex items-center gap-1">
													{tipCategory.category === "Safety" && <Shield className="w-3 h-3" />}
													{tipCategory.category === "Cultural" && <Globe className="w-3 h-3" />}
													{tipCategory.category === "Budget" && <DollarSign className="w-3 h-3" />}
													{tipCategory.category}
												</h4>
												<ul className="text-xs text-muted-foreground space-y-1">
													{tipCategory.tips.slice(0, 2).map((tip, i) => (
														<li key={i} className="flex items-start gap-1">
															<div className="w-1 h-1 bg-muted-foreground rounded-full mt-1.5" />
															{tip}
														</li>
													))}
												</ul>
											</div>
										))}
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Cultural Insights */}
						{trip_planner_result.cultural_insights?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 0.9 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Heart className="w-5 h-5 text-primary" />
											Cultural Insights
										</CardTitle>
									</CardHeader>
									<CardContent className="space-y-2">
										{trip_planner_result.cultural_insights.map((insight, index) => (
											<div key={index}>
												<h4 className="font-medium text-sm">{insight.city}</h4>
												<ul className="text-xs text-muted-foreground space-y-1">
													{insight.insights.slice(0, 2).map((item, i) => (
														<li key={i} className="flex items-start gap-1">
															<div className="w-1 h-1 bg-muted-foreground rounded-full mt-1.5" />
															{item}
														</li>
													))}
												</ul>
											</div>
										))}
									</CardContent>
								</Card>
							</motion.div>
						)}

						{/* Emergency Info */}
						{trip_planner_result.emergency_info?.length > 0 && (
							<motion.div
								initial={{ opacity: 0, y: 20 }}
								animate={{ opacity: 1, y: 0 }}
								transition={{ delay: 1.0 }}
							>
								<Card>
									<CardHeader className="pb-3">
										<CardTitle className="flex items-center gap-2 text-lg">
											<Phone className="w-5 h-5 text-primary" />
											Emergency Info
										</CardTitle>
									</CardHeader>
									<CardContent className="space-y-2">
										{trip_planner_result.emergency_info.map((info, index) => (
											<div key={index}>
												<h4 className="font-medium text-sm">{info.city}</h4>
												<div className="grid grid-cols-2 gap-1 text-xs">
													{info.important_numbers.map((number, i) => (
														<div key={i} className="flex justify-between">
															<span>{number.service}:</span>
															<span className="font-medium">{number.number}</span>
														</div>
													))}
												</div>
											</div>
										))}
									</CardContent>
								</Card>
							</motion.div>
						)}
					</div>
				</div>

				{/* Actions */}
				<motion.div
					initial={{ opacity: 0, y: 20 }}
					animate={{ opacity: 1, y: 0 }}
					transition={{ delay: 1.1 }}
					className="text-center mt-8"
				>
					<Button onClick={onNewTrip} size="lg" className="bg-primary hover:bg-primary/90">
						Plan Another Trip
					</Button>
				</motion.div>
			</div>
		</div>
	);
}
